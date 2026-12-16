# Compatibility Reading Old Data and Data From New Versions

A data system rarely stands still. Today a learning progress record has the fields `learnerId`, `lessonId`, `completed`, and `secondsSpent`; tomorrow the product wants to add the last activity timestamp, distinguish "not started" from "in progress," or change identifier representations. Meanwhile, **the database still holds old records**, some processes have upgraded while others have not, and messages in queues may be reprocessed days later.

The core challenge of **schema evolution** is not merely changing an object structure or adding a column. It is maintaining **the ability to read and accurately interpret data across multiple versions**, including historical data, data from newer writers, and readers at different rollout stages. A file may decode syntactically yet remain **semantically wrong** if units, defaults, access permissions, or enum interpretations have changed.

In **Data Oriented Programming (DOP)**, data has an explicit contract, processing is separated from physical representation, and mutable state is bounded. This is especially valuable when evolving schemas: we can read multiple external versions and convert them into **one internal canonical model** for transformation functions. AoS, SoA, AoSoA, ECS, or cache/SIMD optimizations can continue evolving without forcing every consumer to understand new storage structures.

> **Principle:** Compatibility is a **directional** relationship between *who wrote the data* and *which version of the reader reads it*. You must state the compatibility direction, any lossy cases, and rules for unknown versions; you cannot simply label something "backward compatible" and assume all old and new records are safe.

## 1. Why Must a System Read Multiple Versions Simultaneously?

Consider a learning progress aggregation service comprising a write API, current record store, event queue, and reading dashboard.

```text
Time T0:
  Writer V1  ------> Storage holds V1 ------> Reader V1

Time T1 (rolling upgrade):
  Writer V1  --+                       +--> Reader V1
              +--> Storage V1 + V2 --+
  Writer V2  --+                       +--> Reader V2

Time T2:
  Writer V2  ------> Storage V1 + V2 --> Reader V2
                     (old records still exist)
```

Even when all writers have moved to V2, **storage does not automatically rewrite historical contents**. With log replay, backups, old export files, or offline devices, new readers can still encounter V1 long afterward. Conversely, during T1, **V1 readers may encounter data written by new writers**, depending on routing and protocols.

Therefore, at least four questions must be answered: which format current writers emit, which formats readers support, how long old data is retained, and who decides when emitting a new format is permitted.

## 2. Two Compatibility Directions and the Readability Matrix

In schema literature, names can be interpreted from either the reader's or writer's viewpoint. To avoid ambiguity, this lesson uses **explicit data directions**:

| Guarantee needed | Common term | Example |
|---|---|---|
| **New reader reads data created by old writer** | Backward-reading compatibility | Reader V2 reads records stored by V1. |
| **Old reader reads data created by new writer** | Forward-reading compatibility | Reader V1 still accurately reads records written by V1.1. |
| **Both directions** | Bidirectional or full compatibility | V1 and V1.1 read each other's data under the contract. |
| **Neither direction guaranteed** | Breaking change | Reader V1 does not understand V2, and Reader V2 lacks a V1 decoder. |

**Do not confuse "runs without error" with preserving meaning.** If an old reader ignores a new field used to restrict access permissions, it can parse the data successfully yet enforce the wrong access policy. Parseability is a technical prerequisite; **semantic compatibility** requires the business outcome to remain valid.

An illustrative matrix to verify direction explicitly:

| Reader \ Data | Basic V1 | V1.1 adding optional field | V2 changing state model |
|---|---|---|---|
| **Reader V1 accepts unknown fields** | Reads correctly | Can read V1 portion correctly if new field doesn't alter old fields' meaning | **Must not be assumed**; this lesson's example rejects major version 2. |
| **Reader V1 validates exact fields** | Reads correctly | May reject due to extra field | Usually rejects. |
| **Reader V2 supports V1 and V2 adapters** | Reads and normalizes | Reads and normalizes | Reads and normalizes. |

The matrix is **a contract example**, not a universal default rule of JSON, Avro, Protobuf, or every library. Different systems have different unknown-field policies, default behaviors, and schema negotiation rules.

## 3. Distinguishing Schema Version From Deployment Version

Several kinds of versions often exist simultaneously:

- **Application version:** the running service release, e.g., `2026.12.0`; does not necessarily match record format.
- **Data contract version:** record structure and semantics, identified by `schemaVersion`, schema ID, or another convention.
- **Internal version:** RAM layout, table organization, indexes, caches, ECS structure, or SoA/AoSoA choices.
- **Record-instance version:** revision of a specific record for optimistic concurrency; not the format version.

**Do not use a single integer for all four meanings.** An API V2 might run on app release 10, write wire V1 during compatibility periods, while a specific record sits at revision 43. Changing an in-memory layout to columnar arrays for cache efficiency does not require bumping `schemaVersion` if externally observable exchange data does not change.

The version can live in each record, an event envelope, a file header, or storage metadata. What matters is that readers have **reliable information to choose a decoder**, rather than guessing from the presence of a field whose name could collide.

## 4. Example V1: Initial Learning Progress Contract

Suppose version 1 stores progress per `(learnerId, lessonId)` pair as follows:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "completed": false,
  "secondsSpent": 120
}
```

V1 specification:

| Field | JSON Type | Required? | Meaning |
|---|---|---|---|
| `schemaVersion` | Integer | Yes | Value `1` for the V1 format family. |
| `learnerId` | Non-empty string | Yes | Learner identity. |
| `lessonId` | Non-empty string | Yes | Lesson identity. |
| `completed` | Boolean | Yes | Whether the lesson is completed. |
| `secondsSpent` | Non-negative integer, exact in JS safe integer range | Yes | Total study time in **seconds**. |

In this example, `completed: false` only means **completion not confirmed**, not whether the learner *has not started* or *is in progress*. This becomes crucial when upgrading to a multi-state model: you cannot infer a detail that V1 never recorded.

Beyond field types, specify whether a record represents **current state** or **a historical event**. With current state, a `(learnerId, lessonId)` pair should have only one logical record in a given store version. With events, one lesson can emit multiple records, giving counts of `completed` a different meaning. Schema changes must not silently alter statistical units.

## 5. Adding an Optional Field: V1.1 Preserves the Base Contract

The product team wants to add the most recent activity timestamp. A soft extension path is **keeping `schemaVersion: 1`** and adding an optional `lastActivityEpochMs` field with these rules:

- The value may be **absent** if the record was created before the field was added.
- If present, it is a non-negative integer in **milliseconds since Unix epoch UTC**.
- For old V1 data, new readers represent this value as **unknown**, not defaulting to `0` or the current time.
- The meanings of existing V1 fields **do not change**.
- V1 readers read only the fields they know **if the contract permits ignoring unknown fields**.

A V1.1 record:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "completed": false,
  "secondsSpent": 120,
  "lastActivityEpochMs": 1760000000000
}
```

This is an example of **compatibility within the same schema family**, not automatically a major V2 format. If a V1 reader uses a validator with `additionalProperties: false`, adding `lastActivityEpochMs` can cause V1.1 to be rejected. Thus, the unknown-field policy must be verified against **actual reader code**, not assumed from JSON's flexibility.

### "Absent," `null`, `0`, and Non-Uniform Defaults

An *absent* `lastActivityEpochMs` can mean the timestamp is unknown; `null` can also be contracted as unknown; whereas `0` is the Unix epoch timestamp, **not a harmless default**. If the domain distinguishes *never recorded* from *explicitly cleared by user*, keep two distinct states in the normalized model instead of collapsing both into `null`.

Even a seemingly minor rule like treating absent `completed` as `false` demands caution: in legacy data, absence could indicate a corrupted record or unverified state. **Defaults must have clear business meaning**, not merely keep the parser from throwing.

## 6. When V2 Is Needed: Potentially Lossy Changes

Later, the product wants to clearly distinguish three states:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";
```

A V2 record uses `status` instead of `completed`:

```json
{
  "schemaVersion": 2,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "status": "in_progress",
  "secondsSpent": 120,
  "lastActivityEpochMs": 1760000000000
}
```

You cannot accurately convert V1 `completed: false` into either `not_started` or `in_progress` because **that information does not exist in V1**. Guessing wrongly could distort the active-learners dashboard count. Similarly, a V1 reader cannot derive `completed` from V2 without an adapter or knowledge of `status`.

We choose **major version 2** for this breaking change and accept that pure V1 readers **cannot read V2**. To upgrade safely, deploy readers capable of understanding both V1 and V2 **before writers begin emitting V2**, or maintain a separate V1 interface for unupgraded consumers.

If an old version must continue running, an alternative is keeping `completed` during transition and adding `status` as an optional field while **requiring consistency** (`completed === (status === "completed")`). Old readers understand `completed`; new readers understand detailed states. This compatibility strategy works only when old information remains true and precedence rules between fields are published; it raises the cost of maintaining dual representations during transition.

## 7. A Normalized Model Decouples DOP Logic From Wire Versions

Rather than forcing every business function to check `schemaVersion` and field names, you can build a **boundary adapter** (*upcaster/adapter*) converting all supported versions into one internal model:

```ts
type ActivityStatus =
  | "not_started"
  | "in_progress"
  | "completed"
  | "unknown_non_completed";

type CanonicalProgress = Readonly<{
  learnerId: string;
  lessonId: string;
  completed: boolean;
  activityStatus: ActivityStatus;
  secondsSpent: number;
  lastActivityEpochMs: number | null;
}>;
```

`unknown_non_completed` is an **intentional** value, meaning V1 only confirmed non-completion and lacks **enough information** to distinguish the two new states. It must not be added into `in_progress` or `not_started` statistics automatically. Thus, normalization avoids fabricating data.

Conceptual processing flow:

```mermaid
flowchart LR
    A[Historical V1 data] --> D[Decoder and V1 adapter]
    B[V1.1 data] --> D
    C[V2 data] --> E[Decoder and V2 adapter]
    D --> F[CanonicalProgress model]
    E --> F
    F --> G[Calculations, API, batch, analytics]
```

Remember: **a normalized model does not make missing data complete**. If an algorithm needs exact three-level status, it must reject, handle separately, or require enrichment for `unknown_non_completed` records from V1. A shared model only makes information limits explicit.

## 8. TypeScript: A Decoder Reading V1, V1.1, and V2

The following TypeScript example requires no external libraries. It assumes input has already been parsed from JSON into JavaScript values; **never trust data types just because JSON parsed**. Field-reading helpers validate types, domains, and versions before constructing internal values.

```ts
function asRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("Payload must be a JSON object");
  }
  return value as Record<string, unknown>;
}

function requireId(row: Record<string, unknown>, key: string): string {
  const value = row[key];
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`${key} must be a non-empty string`);
  }
  return value;
}

function requireSeconds(row: Record<string, unknown>): number {
  const value = row.secondsSpent;
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("secondsSpent must be a non-negative safe integer");
  }
  return value;
}

function optionalEpochMs(value: unknown): number | null {
  // This lesson's contract treats both absent and null as 'unknown'.
  if (value === undefined || value === null) return null;
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("Invalid lastActivityEpochMs");
  }
  return value;
}

const V2_STATUSES = ["not_started", "in_progress", "completed"] as const;

function decodeProgress(input: unknown): CanonicalProgress {
  const row = asRecord(input);
  const learnerId = requireId(row, "learnerId");
  const lessonId = requireId(row, "lessonId");
  const secondsSpent = requireSeconds(row);

  switch (row.schemaVersion) {
    case 1: {
      if (typeof row.completed !== "boolean") {
        throw new Error("V1 requires boolean completed");
      }
      return {
        learnerId,
        lessonId,
        completed: row.completed,
        activityStatus: row.completed
          ? "completed" : "unknown_non_completed",
        secondsSpent,
        lastActivityEpochMs: optionalEpochMs(row.lastActivityEpochMs)
      };
    }

    case 2: {
      const status = row.status;
      if (typeof status !== "string" ||
          !V2_STATUSES.some(s => s === status)) {
        throw new Error("V2 has unsupported status");
      }
      if (!("lastActivityEpochMs" in row)) {
        throw new Error("V2 requires lastActivityEpochMs field");
      }

      return {
        learnerId,
        lessonId,
        completed: status === "completed",
        activityStatus: status as typeof V2_STATUSES[number],
        secondsSpent,
        lastActivityEpochMs: optionalEpochMs(row.lastActivityEpochMs)
      };
    }

    default:
      throw new Error(`Unsupported schemaVersion ${String(row.schemaVersion)}`);
  }
}
```

**Chosen decoder behavior:** V1 and V1.1 share `schemaVersion: 1`; `lastActivityEpochMs` is optional and `null` is accepted as unknown; V2 requires the field **to be present**, while allowing `null` per contract. Other **unknown fields** are ignored in this illustration. Ignoring should only be used for extension fields that do not alter the meaning of existing fields; untrusted inputs or strict contracts may require field-restricting validators, unknown-field logging, or separate extension storage.

### Testing the Three Versions

```ts
const oldV1 = {
  schemaVersion: 1, learnerId: "L-01", lessonId: "DOP-01",
  completed: false, secondsSpent: 120
};

const newV11 = {
  schemaVersion: 1, learnerId: "L-01", lessonId: "DOP-01",
  completed: false, secondsSpent: 120,
  lastActivityEpochMs: 1760000000000
};

const majorV2 = {
  schemaVersion: 2, learnerId: "L-01", lessonId: "DOP-01",
  status: "in_progress", secondsSpent: 120,
  lastActivityEpochMs: 1760000000000
};

console.log(decodeProgress(oldV1).activityStatus);
// unknown_non_completed: do not guess V1 false is in_progress.

console.log(decodeProgress(newV11).lastActivityEpochMs);
// 1760000000000

console.log(decodeProgress(majorV2).activityStatus);
// in_progress
```

This snippet validates the fields needed for the illustrative model, but it is not a complete production parser: real systems must also limit JSON size, validate key lengths/identities, verify caller permissions, distinguish data sources, and categorize errors. `schemaVersion` or `learnerId` inside a payload **is not authentication proof** that a writer is trustworthy.

## 9. Preserving Forward Compatibility: Testing With Real Old Readers

Suppose Reader V1 picks only core fields and **intentionally ignores unknown fields**:

```ts
function oldReaderV1(input: unknown): {
  learnerId: string;
  completed: boolean;
  secondsSpent: number;
} {
  const row = asRecord(input);
  if (row.schemaVersion !== 1 || typeof row.completed !== "boolean") {
    throw new Error("Not supported V1 data");
  }
  return {
    learnerId: requireId(row, "learnerId"),
    completed: row.completed,
    secondsSpent: requireSeconds(row)
  };
}

console.log(oldReaderV1(newV11).completed); // false

// oldReaderV1(majorV2) will throw because schemaVersion = 2.
```

That the old reader reads `newV11` **holds only for a reader with this exact behavior**. If the real V1 deployment requires an exact set of fields or rejects `lastActivityEpochMs`, the outcome can differ. Pull the **actual V1 consumer artifact** into compatibility tests rather than writing a fresh parser and claiming it represents deployed consumers.

A security consideration: an old reader ignoring a new field like `visibility: "private"` might publish data that the new writer intended to keep private. Therefore, **not every optional field can be added while remaining semantically compatible**. Fields involving authorization, billing, safety, data policies, or algorithm selection may require bumping the major version, blocking old writers, or adjusting rollout order.

## 10. Typically Compatible vs. Breaking Changes

| Change | Compatibility | Reason / condition |
|---|---|---|
| Add **optional** field with independent meaning | Usually easy for new readers reading old data | New reader has rules for absent data. |
| Add optional field for old readers | **Conditional** | Old readers must permit unknown fields; new field must not alter old fields' meaning. |
| Add **required** field | Easily breaks reading old data | V1 records lack the field; real values cannot be conjured from nothing. |
| Rename `completed` to `status` and drop old field | Usually breaking | Old readers looking for `completed` fail; new readers need adapters. |
| Change `secondsSpent` from seconds to milliseconds | **Semantically** breaking | Parser still sees a number, yet values are off by 1,000×. |
| Change `u32` to `u64` in fixed binary layout | Breaking in **offset/width** | Old readers may misread trailing bytes of the field. |
| Add an enum value | Conditional, often risky | Old readers may fail on the new case or misapply a default. |
| Widen range/length of a field | Conditional | Old readers may have tighter limits or unrepresentable types. |
| Change ID from number to string | Usually breaking | Different wire type and potentially different comparison rules or leading zeros. |
| Reorder JSON object fields | Usually harmless if readers access by name | Does not apply to positional binaries or unusual order-dependent parsers. |
| Add indexes, change AoS to SoA in RAM | Does not necessarily change wire schema | Purely an internal layout change if outputs remain identical. |

**Note on specific schema formats:** compatibility depends on serializer rules. Protobuf uses field numbers and wire types, Avro uses writer/reader schema resolution, while JSON Schema can forbid or permit additional properties. Never mechanically apply one "always compatible" table across all technologies.

## 11. Unknown Fields and Unknown Enums: Accept or Reject?

A reader usually has three strategies when encountering an unknown field:

1. **Reject:** appropriate when strict contracts are required or new fields may affect safety. Trade-off: rolling upgrades need tighter coordination.
2. **Intentionally ignore:** can support optional extensions when new fields do not alter existing semantics. Monitor unknown-field counts to catch schema drift.
3. **Preserve extensions:** appropriate if an intermediary service **reads and writes back** without losing newer data. Bound sizes, restrict allowed fields, and avoid leaking sensitive fields.

**Ignoring on read differs from dropping on write-back.** A V1 intermediary service might read V1.1, edit `secondsSpent`, and re-serialize only V1 fields. `lastActivityEpochMs` disappears: Reader V1 raises no error, yet new data was silently lost in a **read–modify–write** cycle. If round-tripping must preserve unknown fields, preserve extension data explicitly or forbid old readers from rewriting new records.

For enums, an unknown case cannot always be mapped to `"other"` safely. If a new status is `"blocked"` or `"revoked"`, treating it as `"in_progress"` can be severely wrong. You can use `Unknown(rawValue)` internally, reject unprocessable tasks, or require consumers to upgrade before writers emit new enums. **Never assume an unknown enum maps to the safest state unless specified by the contract.**

## 12. Missing Data: Upcasting Cannot Always Recover History

Upgrading V1 booleans to V2 three-state enums illustrates the limits of upcasting:

```text
V1 completed = true  ------> V2 status = completed

V1 completed = false ------> ?
                           ├── not_started  (cannot infer)
                           └── in_progress  (cannot infer)

Canonical model: unknown_non_completed
```

If another historical source recorded study start times, you can **enrich** V1 from it, but that is a **data migration** with evidence sources, tests, and conflict rules—not an automatic consequence of changing boolean to enum.

Three typical options when information is missing:

- **Keep "unknown" explicit:** appropriate when honesty to source data is needed; dashboards can display an "insufficient data" bucket.
- **Policy-based inference:** used only when business approves a rule (e.g., from verified evidence); record provenance and limit analytics impact.
- **Skip operations requiring the new granularity:** a total-completions report can still run, while a predictive model needing not-started vs. in-progress must require complete data.

A successful schema change **does not mean every historical record was enriched**. Preserving `null`, `unknown`, or provenance is sometimes a data quality requirement, not a parser weakness.

## 13. Rolling Upgrade: Expand → Migrate → Contract

A common strategy is **expand–migrate–contract**, letting a system read/write multiple versions without stopping all services at once.

```mermaid
flowchart LR
    A[1. Expand: readers support V1 and V2] --> B[2. Migrate: backfill old data]
    B --> C[3. Switch: writers begin emitting V2]
    C --> D[4. Observe: monitor errors and old consumers]
    D --> E[5. Contract: drop V1 path when truly safe]
```

For the breaking change from `completed` to `status`, a concrete plan:

1. **Finalize schemas and tests:** publish the V2 contract, V1 reader adapter, `unknown_non_completed` rules, and uninferable cases.
2. **Upgrade readers first:** deploy decoders supporting both V1 and V2 to APIs, workers, batch jobs, dashboards, export pipelines, and relevant ops tools.
3. **Expand storage if needed:** add an optional `status` column or V2 store without immediately deleting `completed`.
4. **Controlled backfill:** migrate historical data under agreed policies; mark insufficient records instead of guessing states.
5. **Switch writers to V2:** once all controlled consumers are proven V2-capable or isolated from V2, emit the new payload. You can roll out gradually by partition/user cohort.
6. **Observe in production:** track counts by `schemaVersion`, decoder errors, unknown fields, consumer lag, retries, dead-letter queues, and discrepancies between both paths.
7. **Contract:** remove V1 decoders/columns only after addressing historical data, backups, queued messages, offline devices, and rollback windows per retention policy.

**Order matters:** if writers emit V2 before old readers upgrade, old readers can fail and accumulate dead-letter queues. If V1 support is removed before old data reaches end-of-life, the system loses replay/backfill capability. Having "updated all running services" does not guarantee safety for **data resting on disk and in logs**.

### Dual-Write and Dual-Read Are Not Automatically Safe

During transition, a system may write both `completed` and `status`. However, the two values can become inconsistent if one code path updates only one field, or two streams write conflicting values to two stores. If using dual-write, keep one source of truth, enforce invariants, and use appropriate atomic/synchronized updates.

Similarly, **shadow reads** (reading both old and new paths and comparing results) help catch discrepancies before cutover, but should not let both paths write shared state without clear side-effect rules. DOP encourages keeping transformations pure and comparing on stable snapshots before publishing.

## 14. Event Data, Snapshots, and Replay Have Distinct Needs

In **event sourcing** or batch logs, events can be stored for a long time. During replay, a new reader must decode events written under old schemas, or a repeatable migration process must convert them to the new format.

For example, a V1 `LessonCompleted` event contains only `(learnerId, lessonId)`, whereas V2 adds `completedAtEpochMs`. If V1 never recorded the completion timestamp, **do not use replay time** as `completedAt` without marking it as inferred data. The delay between event occurrence and replay can be huge.

Also separate:

- **Event schema version:** content and semantics of the event.
- **Aggregate state version:** logical state version after applying events.
- **Snapshot storage version:** how state is materialized for fast recovery.
- **Consumer checkpoint:** position read in the log so retries do not double-count.

A correctly parsed event can still be applied repeatedly on retries; implementations need **idempotency**, event ordering, and conflict resolution. Schema evolution **does not guarantee exactly-once processing**. When running a pipeline across versions, test replaying from old checkpoints to new states and compare business invariants, not just whether the parser throws exceptions.

## 15. Binary and Columnar Contracts: Layout Changes Need Rules

The examples above use JSON, where fields are named and many readers can skip extra fields. In **positional binary** formats, changing a field's width shifts all subsequent field offsets. If V1 has `u32 secondsSpent` and Writer V2 changes it to `u64` at the same offset, Reader V1 may misread the first four bytes of the new field and corrupt subsequent fields.

For binary protocols, specify **endianness, width, signedness, length/framing, version, and unknown-field rules**. Tagged or length-delimited formats may allow certain extensions; a fixed 28-byte record format will not naturally accept 36-byte records if old readers require exactly 28 bytes. **Source-code type names are not the wire byte contract.**

At the internal storage layer, we can transform:

```text
AoS: [{ learnerId, lessonId, secondsSpent, ... }, ...]

SoA: learnerId[] | lessonId[] | secondsSpent[] | ...

AoSoA: block 0 { learnerId[B], secondsSpent[B], ... }
       block 1 { learnerId[B], secondsSpent[B], ... }
```

If decoders/encoders preserve the logical contract, changing AoS→SoA can avoid **changing the exchange schema**. However, when iterating columns to build payloads, preserve the `index/lane → same entity` mapping, consistent lengths, and null/missing rules. Misaligning columns can produce payloads that are completely valid JSON or binary yet mix data from two different learners.

## 16. Compatibility Beyond Field Structure

Schema evolution is not just a list of fields. These factors are also part of the contract:

| Factor | Silent change example | Consequence |
|---|---|---|
| **Units** | `secondsSpent` from seconds to milliseconds | Quantities off by 1,000× despite still being numbers. |
| **Numeric range** | Allowing `secondsSpent` past JS safe integer | Precision loss when passing through JSON/JavaScript. |
| **Null meaning** | `null` from "unknown" to "deleted" | Old readers apply wrong business logic. |
| **Enum values** | Adding `suspended` to status field | Old consumers may map it to an unsafe default state. |
| **Identifiers** | Changing local ID to global ID | Joins, indexes, and authorization checks can fail. |
| **Access permissions** | Adding a field indicating whether data is private | Old readers ignore the field and leak private data. |
| **Record ordering** | API used to return chronological order, now arbitrary | Consumers taking "latest record" from first item break. |
| **Consistency** | Snapshot used to be point-in-time, now stitched from multiple sources | Totals and fields may not reflect one logical state. |
| **Defaults** | Missing `completed` treated as `false` | Masks corrupt records or erases "unknown" state. |
| **Rounding rules** | Floats stored as f32 instead of f64 | Precision loss affecting equality checks and aggregations. |

In DOP, this contract should be expressed **as explicitly as possible** before building transformations. If a change alters data meaning, it cannot be called compatible merely because deserialization succeeds.

## 17. Compatibility Matrix Testing and Rollback Capability

Testing `decode(encode(value))` with the same version alone is insufficient: writer and reader might share a rule bug while round-tripping passes. You need **golden fixtures** from each version and a directional test matrix.

| Fixture or scenario | Reader V1 (old) | Reader V2 (new) | Required verification |
|---|---|---|---|
| Basic V1 `completed=false` | Reads correctly | Reads, `activityStatus=unknown_non_completed` | Do not infer `in_progress`. |
| V1.1 with `lastActivityEpochMs` | Reads if old reader allows unknown fields | Reads, preserves timestamp | Added data does not change V1 field semantics. |
| V2 `status=in_progress` | Rejects per illustrative contract | Reads correctly | Do not let old readers silently misinterpret. |
| V2 `status=completed` | Rejects | Reads, `completed=true` | Both canonical fields remain consistent. |
| V2 with unknown `status` | Rejects | Rejects or handles explicitly per contract | Never turn unknown into completed. |
| V1 missing `completed` | Rejects | Rejects | Never fabricate a fake default. |
| V2 missing `lastActivityEpochMs` | Rejects | Rejects per lesson's V2 contract | Distinguish missing from allowed `null`. |
| `secondsSpent=-1`, `NaN`, or numeric string | Rejects | Rejects | Do not coerce types silently. |
| `schemaVersion=99` | Rejects | Rejects with observable error | Do not attempt to parse an unknown format. |
| Pre-existing V1 records | Reads correctly | Reads correctly after writer upgrade | New readers do not drop historical support prematurely. |

Test with the **real V1 reader** or a packaged build of the old version. Every major schema change should have fixed golden vectors/fixtures, tests for new writer ↔ old reader when required, new reader ↔ old writer, and integration tests against existing stored data.

### Rollback Is More Than Downgrading the Application

If Writer V2 has written data unreadable by Reader V1, reverting to the V1 application binary can render all new data inaccessible. A rollback plan must specify: whether V2 writes must stop, whether a V2→V1 conversion path exists, which new data cannot be represented in V1, and how old consumers will read a store containing mixed versions.

To keep rollback safe, many systems maintain a **dual-format period or compatibility window**, allowing old software to run without reading V2 or keeping a shared reader ready. If V2 holds information V1 has nowhere to store, downgrading can **lose data**; assess and publish this upfront rather than hiding it behind a cast.

## 18. Operational Observability, Security, and Memory Bounds

When readers serve multiple schemas, beyond correctness there are operational and security costs:

- **Track record proportions by version:** how many V1, V1.1, and V2 records exist in storage, queues, and APIs per source; do not guess from running service versions.
- **Track decoder errors:** unknown versions, unknown enums, missing fields, type mismatches, schema drift, and authorization errors; categorize errors instead of lumping them as "JSON error."
- **Limit payload size and nesting:** untrusted inputs can trigger huge allocations or deep recursion; supporting multiple versions does not mean accepting arbitrary objects.
- **Control extension fields:** preserving unknown fields can retain sensitive data or inflate memory; enforce quotas, allowlists, or controlled storage.
- **Limit supported versions:** each legacy adapter carries maintenance, testing, and security cost; retirement plans must inventory remaining stored data and consumers.
- **Maintain single source of truth:** when dual-writing two fields, monitor divergence and automatically block publication if invariants fail.

On batch hot paths, converting each V1 record into multiple temporary objects before aggregating can create GC pressure. One optimization is **block-wise decoding**, validating contracts at the boundary, and writing into SoA column buffers or local accumulators before emitting results. However, **never optimize by skipping schema validation**. Measure validation cost alongside I/O throughput, allocations, cache misses, and business accuracy.

For compatibility metrics, watch **statistical bias**: Reader V2 may process more V1 than V2 due to historical data; a low error rate on new data does not prove the V1 decoder can be deleted. Test replaying/restoring from old snapshots on representative data before contracting the contract.

## 19. Checklist for Designing and Rolling Out a Schema Change

1. **Define logical data and units:** what state/event does the old version represent, with what types, nulls, ranges, enums, access permissions, and timestamps?
2. **Inventory writers and readers:** which services, jobs, consumers, offline clients, backups, replays, and integrations read the data?
3. **Classify the change:** optional field addition, type change, rename, unit change, enum expansion, security policy change, or wire layout change?
4. **Write a directional matrix:** can old readers read new writers, can new readers read old data, and under what exact conditions?
5. **Define missing/null/unknown:** how will historical records lacking the new field be represented without risking false inference?
6. **Build a normalizing adapter:** support only declared versions, reject unknown versions, and represent missing data with explicit states.
7. **Define unknown-field rules:** ignore, reject, or preserve; does it impact security or lose data on read–modify–write?
8. **Upgrade readers before writers on breaking changes:** plan rolling rollout, transition period, and criteria allowing writers to emit the new version.
9. **Prepare historical data:** migration, backfill, replay, retry/idempotency policies, retention, and snapshot/backup inventory.
10. **Test multiple versions:** golden fixtures, real old readers, edge cases, invalid inputs, binary protocols, and rollback behavior.
11. **Monitor and contract:** use metrics on actual data and old consumers, not just service upgrade percentages; remove V1 paths only when safe.
12. **Measure performance at the right layer:** separate decoder overhead, layout conversion, allocations/GC, cache/SIMD, and end-to-end storage/access time.

## 20. Practice Exercises

A learning platform stores millions of V1 progress records and is developing a V2 dashboard. V1 has `completed: boolean`; V2 wants `status: not_started | in_progress | completed`, adds `lastActivityEpochMs`, and reports statistics by status.

1. **Draw the compatibility matrix:** Under what conditions can Reader V1 and V2 read V1, V1.1, and V2 data? What changes if Reader V1 rejects all unknown fields?
2. **Choose a V1 policy:** when `completed=false`, can you conclude the learner is studying? Propose a normalized model that avoids fabricating information and a dashboard displaying honest metrics.
3. **Validate new data:** Writer V2 sends `status=blocked`, `secondsSpent="120"`, and omits `lastActivityEpochMs` from the payload. What should the lesson's decoder do in each case? When should the schema be bumped to allow the new value?
4. **Design the upgrade path:** propose the order of deploying readers, updating the DB, backfilling, enabling Writer V2, monitoring, and retiring schema V1. State the gate criteria for each step.
5. **Prevent data loss:** a V1 service reads a V1.1 payload containing `lastActivityEpochMs`, updates `secondsSpent`, and writes it back. How do you prevent the timestamp field from vanishing when the V1 serializer only knows old fields?
6. **Test rollback:** Writer V2 has written to a shared store, yet you must revert to Reader V1. State which options remain safe and which information cannot be converted back to V1.
7. **Binary contracts:** if V1 files store `u32 secondsSpent` at a fixed offset and V2 upgrades it to `u64`, why can't you just change the code type and consider it compatible? What versioning, framing, and golden vectors are needed?
8. **DOP optimization:** if V1/V2 adapters normalize millions of records and sum by course, compare converting everything into AoS objects versus decoding directly into SoA columns or batch accumulators. Which cache, GC, and correctness metrics matter?

**Takeaway:** **Backward compatibility** means new readers understand old data; **forward compatibility** means old readers understand new data, and both hold only under specifically tested contracts. When evolving schemas in DOP, separate readers/adapters from business logic, represent missing or unknown data honestly, protect semantics and authorization, upgrade readers before emitting breaking schemas, and test history, rollback, and batch jobs. AoS/SoA/AoSoA, ECS, or SIMD layout optimizations can proceed independently as long as the exchanged data contract remains intact.

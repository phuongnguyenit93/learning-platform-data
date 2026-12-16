# Deploying Multiple Application Versions Sharing Data

> **Chapter:** Schema Evolution  
> **Module:** DATA_ORIENTED_PROGRAMMING — exploring data-centric programming, explicit contracts, minimizing unnecessary mutable state, and separating processing from data models. This lesson focuses on maintaining data correctness when multiple application versions, APIs, workers, and services run concurrently; design choices connect to memory layout, ECS, batch processing, and performance where appropriate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why deploying software does not mean all processes immediately switch to the same version.
2. Identify coexisting **producer–consumer**, **reader–writer**, and **app-version–schema-version** pairs.
3. Verify compatibility in both directions: new readers reading old data, and old readers reading data produced by new writers.
4. Design an **expand → migrate → contract** sequence to evolve schemas without breaking running versions.
5. Manage ordered migrations, missing/default data, dual-read/dual-write, atomicity, and data freshness.
6. Plan backfills, consistency checks, and idempotency on large datasets.
7. Define rollback windows and conditions permitting dropping fields or switching formats.
8. Distinguish schemas across databases, APIs, events, caches, snapshots, files, and network protocols.
9. Write versioned TypeScript decoders validating `unknown` inputs and normalizing into one internal domain model.
10. Design compatibility matrices, cross-version tests, rollout observability, and go/no-go criteria.
11. Recognize impacts of backfills, serialization, copying, memory retention, and data layouts on performance.
12. Establish versioning policies for offline clients, slow consumers, in-flight jobs, and long-lived records.

## 2. The Real Problem: Application Versions Do Not Change Simultaneously

A system has three API instances, a queue worker, and a shared database. During a rolling deployment, some instances still run `v1` while others already run `v2`:

```text
Client
  |
  v
Load balancer
  |---- API v1 ----|
  |---- API v2 ----|---- Shared database
  |---- API v1 ----|
                     |
Queue ── Worker v1 --|
      └─ Worker v2 --|
```

Even after `v2` builds and deploys cleanly, the system has not necessarily switched completely to v2. V1 processes can still:

- Insert new rows under the old schema.
- Update rows created by v2.
- Read caches or events emitted by v2.
- Continue executing jobs started before deployment.
- Retry messages from hours earlier.
- Serve older clients that cannot upgrade immediately.

If v2 renames a database column and immediately drops the old one, v1 instances fail. If v2 alters event formats without keeping old decoders, v1 workers fail to process new messages.

**Changing schemas in a multi-version environment is a coordination protocol over data and time, not merely an ALTER TABLE command.**

### 2.1. Three Forms of Coexistence

| Form | Example | Risk |
| --- | --- | --- |
| Multiple process versions | API v1 and v2 share one table | Old writers unaware of new columns |
| Multiple data versions | Old and new records in one store | New readers miss or misread old data |
| Multiple protocol versions | Client v1, service v2, worker v1 | Undecodable messages/responses |

A single release may have to handle all three forms at once.

### 2.2. Core Rule

A change is safe for multi-version deployment only when **every reader/writer combination permitted within the rollout window satisfies the contract**. Testing v1 in isolation and v2 in isolation is insufficient; cross-version interactions must be tested.

## 3. Terminology and Version Scopes

- **Application v1/v2:** running code version. Does not necessarily match database version numbers.
- **Database schema:** table/column/index/constraint structure enforced by the DB server.
- **Wire schema:** JSON, binary, event, or API payload structure sent across boundaries.
- **Producer/writer:** side creating or writing data.
- **Consumer/reader:** side reading and interpreting data.
- **Domain model:** valid internal representation used after parsing, validation, and normalization.
- **Compatibility:** ability of a reader to process data written by a writer under published rules.
- **Backfill:** populating new data representations for pre-existing records.
- **Cutover:** moment primary reads/writes switch to the new field or structure.
- **Expand:** extending schemas so both old and new code keep running.
- **Contract:** removing old schema parts only after zero dependencies remain.
- **Feature flag:** switch controlling behavior by version or traffic slice.
- **Rollback:** reverting to a prior code/state safely under a plan.

### 3.1. Code Versions Differ From Data Versions

```text
Application release: api-2026.12.1
Database migration: 20261213_add_display_name
Event schema: user-event/v2
Cache key: user-profile/v3
Persistent snapshot: world-snapshot/v5
```

These numbers need not stay synchronized. What matters is defining and testing the supported mappings between them.

### 3.2. Compatibility Is a Relationship Between Reader and Writer

Define clearly to avoid terminology confusion:

- **New-reader/old-writer compatible:** reader v2 processes data written by writer v1.
- **Old-reader/new-writer compatible:** reader v1 processes data written by writer v2.

Some sources call these *backward compatibility* and *forward compatibility*. Because terms can flip depending on producer vs. consumer viewpoint, rollout plans should write explicitly "reader v2 accepts writer v1" instead of just "backward compatible."

## 4. Compatibility Matrix: The Mandatory Contract

Example across two generations of writers and readers:

| Reader \ Writer | Writer v1 | Writer v2 |
| --- | --- | --- |
| **Reader v1** | Must work | Must work while reader v1 remains active |
| **Reader v2** | Must work while writer v1 remains or unmigrated data exists | Must work |

Not every system must keep all four cells forever. Yet every cell reachable during a rollout stage must be guaranteed.

### 4.1. Schemas A and B Do Not Imply Compatibility Automatically

Suppose v1 knows only:

```json
{
  "id": "U-01",
  "name": "Ngọc"
}
```

V2 wants to change to:

```json
{
  "id": "U-01",
  "displayName": "Ngọc"
}
```

If v2 deletes `name` immediately:

- Reader v1 looks for `name` and gets `undefined`.
- Reader v2 reading only `displayName` drops v1 data.
- JSON with a new field does not mean every client permits unknown properties.
- Renaming a DB column breaks SQL queries, ORM mappings, and stored procedures.

### 4.2. Typically Risky Changes

| Change | Multi-version risk | What to consider |
| --- | --- | --- |
| Add optional field | Old readers may reject unknown fields | Tolerant-reader contract / schema |
| Add required field | Old writers omit the field | Defaults, staging, fallbacks |
| Remove field | Old readers still need it | Contract only after old readers are gone |
| Rename field | Simultaneously loses old name and adds new name | Add + dual-write + backfill |
| Change `string` → `number` | Parsers or business logic diverge | Versioned decoders and migration |
| Change unit VND → xu | Same numeric value, different meaning | New field, clear unit, conversion |
| Change enum | Old readers lack the new member | Unknown handling / feature gates |
| Change constraint | Old writers may violate new constraints | Verify data and writer versions |
| Drop table/index | Old code/queries still use it | Dependency inventory and rollout |
| Change key/ID | Relations, caches, and events diverge | Stable identity, mappings |
| Change message framing | Old readers misparse bytes | Version/discriminator |

**Never assume adding a field is compatible** if old readers enforce strict schemas rejecting unknown fields.

## 5. Boundaries That May Hold Old Data Versions

Legacy records live beyond the primary database:

- Database rows, indexes, materialized views.
- Backups, replicas, CDC logs, and analytics stores.
- Cached keys/values retained until TTL expires.
- Message queues, dead-letter queues, retry topics.
- Event logs used for replay.
- Import/export files and snapshots.
- Browsers or offline mobile apps.
- Cron jobs, batch workers, ops scripts.
- Search index entries or materialized query results.
- In-memory state of long-running processes.
- Entity IDs and component snapshots in ECS/simulations.

A migration may look "done" on the primary table yet still break if queues or backups hold old data before dropping the v1 decoder.

### 5.1. Choose Support Windows Deliberately

Policies might specify:

- API servers support `n` and `n−1` releases for up to two rollouts.
- Event consumers read v1/v2 until the v1 queue retention window expires.
- Old mobile clients are supported for at least a defined grace period.
- V1 snapshots are handled by a standalone decoder/migrator or rejected with clear notices.
- Old caches expire or are invalidated before removing old decoders.

These are policy examples, not mandatory standards. Actual windows depend on product needs, release schedules, and retention rules.

## 6. Expand → Migrate → Contract: The Safe Sequence

```mermaid
flowchart TD
  A["Running: code v1 + old schema"]
  B["EXPAND: add compatible fields/structures"]
  C["Deploy compatible v2: read old, write appropriate format"]
  D["MIGRATE: backfill and verify consistency"]
  E["CUTOVER: switch readers/writers once safe"]
  F["CONTRACT: remove old schemas/decoders"]
  A --> B --> C --> D --> E --> F
```

### 6.1. Expand

Extend schemas without breaking old code:

- Add nullable columns without dropping old columns.
- Add new tables or indexes with appropriate lock/concurrency planning.
- Add v2 decoders while retaining v1 decoders.
- Add new event types/versions while keeping consumers compatible.
- Provide defaults/fallbacks for old writers.

Never add `NOT NULL` constraints to columns unknown to old writers unless DB defaults/logic guarantee old writes remain valid and the change is tested.

### 6.2. Migrate

Gradually move old data into the new representation:

- Backfill existing records.
- Migrate or invalidate caches.
- Reprocess events/snapshots if required.
- Monitor migration progress and error rates.
- Handle concurrent writes arriving during backfill.

Migration does not have to be a single statement and should never assume full-table locks are safe on large datasets.

### 6.3. Contract

Delete old fields, constraints, or APIs only after:

1. Zero old readers still need the field.
2. Zero old writers still write under old semantics.
3. Data migration is sufficiently verified with evidence.
4. Caches/queues/backups per policy no longer need old codecs, or recovery paths exist.
5. Rollback policies for older versions no longer require the field.
6. Observability confirms traffic runs safely on the new path.

**Only at contract do you physically remove old schema elements.** Many teams separate contraction into its own release to minimize blast radius.

## 7. Running Case Study: Renaming `name` to `display_name`

Suppose a PostgreSQL table has:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);
```

Code v1 reads and writes `name`. Code v2 wants to rename it to `display_name`, yet millions of rows exist and many instances still run v1.

Goals:

- Zero downtime during rolling deployment.
- Never read stale values while old and new writers alternate updates.
- Preserve code rollback capability prior to contraction.
- Ensure `name` and `display_name` share identical business meaning during transition.
- Retain the old field until every old consumer's dependency ends.

### 7.1. Phase P0 — Legacy System

```text
Database: id, name
Application v1:
  READ name
  WRITE name
```

### 7.2. Phase P1 — Expand Schema First

```sql
-- PostgreSQL: add nullable column, leave old column untouched.
ALTER TABLE users
ADD COLUMN display_name TEXT;
```

`display_name` starts nullable. Writer v1 can still insert/update `name` unaware of the new column.

**Note:** A simple statement does not guarantee zero locks. Specific databases and versions acquire metadata/DDL locks. On large tables, check deployment plans, lock durations, and real migration tooling.

### 7.3. Phase P2 — Deploy Compatible New Code

While **writer v1 and writer v2 coexist**, the example's safe rule is:

| Code | Read | Write |
| --- | --- | --- |
| v1 | `name` | `name` |
| v2 (compatibility mode) | `name` | `name` and `display_name` in the same transaction |

Because writer v1 updates `name` without updating `display_name`, reader v2 **must not prioritize `display_name` during this window**. Prioritizing it reads stale values:

```text
T1: name="Mai", display_name="Mai"
T2: writer v1 updates name="Lan"
T3: display_name remains "Mai"
T4: reader v2 prefers display_name → wrongly reads "Mai"
```

This is a classic dual-read bug when naively taking "the new field if non-null."

### 7.4. V2 Writing Both Fields Atomically

One update in a single SQL statement:

```sql
-- PostgreSQL; $1 is new name, $2 is user ID.
UPDATE users
SET name = $1,
    display_name = $1
WHERE id = $2;
```

Because both fields update in one DB statement/transaction, a single v2 update never leaves half-old, half-new rows after commit. Across multiple tables, services, or event streams, atomicity requires separate design.

### 7.5. Phase P3 — Confirm Zero V1 Writers and Backfill

Once every write path is upgraded (APIs, jobs, crons, admin consoles, batch importers), synchronize historical rows:

```sql
-- Illustrative for small tables or controlled batch execution.
UPDATE users
SET display_name = name
WHERE display_name IS DISTINCT FROM name;
```

**Read from `display_name` only after zero `name`-only writers remain, backfill completes, and invariants pass.** For large tables, use small batches controlling locks and DB load (covered later).

### 7.6. Phase P4 — Cutover New Readers

Once data is consistent:

| Remaining code | Read | Write |
| --- | --- | --- |
| v1 reader (if any) | `name` | Zero v1 writers left |
| v2 reader | `display_name` | `name` and `display_name` |

While any v1 reader remains, writer v2 must keep maintaining `name`. A feature flag can control when reads switch so rolling back reads is easy.

### 7.7. Phase P5 — Stop Writing Old Field, Then Contract

Once all old readers are gone and v1 code rollback is no longer needed:

1. Switch writer v2 to write only `display_name`.
2. Observe a stabilization window.
3. Verify zero queries/dependencies reference `name`.
4. Add new constraints if needed and drop the old column in a separate release.

```sql
-- Run only after all dependencies and rollback paths are gone.
ALTER TABLE users
DROP COLUMN name;
```

Evaluate locks, replication, backups, ORMs, and migration tools before running production DDL. After dropping, plain v1 code rollback is unsafe; use forward-fixes or prepared data/schema recovery plans.

## 8. Why Dual-Write Does Not Solve Everything Automatically

Dual-write is a transition mechanism, not an unconditional cure-all.

### 8.1. Two Columns in the Same Transaction

When two columns sit in the same table, one statement or transaction updates both atomically. If either fails, the whole transaction rolls back.

### 8.2. Two Separate Systems

If an app updates a database and then emits an event or updates a search index, the two operations are not atomic:

```text
1. UPDATE database → COMMIT
2. SEND event → network error

Database has new state, yet event was never emitted.
```

To keep databases and event buses consistent, consider the **transactional outbox**: write the outbox record in the same DB transaction as the data change, then let a dispatcher publish and consumers process idempotently.

### 8.3. Out-of-Order Execution or Retries

Two writers updating one field concurrently risk last-write-wins or optimistic concurrency conflicts. With versioning/revisions, check revision on update:

```sql
-- Illustrative optimistic concurrency on a table with a revision column.
UPDATE users
SET name = $1,
    display_name = $1,
    revision = revision + 1
WHERE id = $2 AND revision = $3;
```

Note the initial table in Section 7 lacked `revision`; this variant assumes the column was added and migrated properly. Callers must check updated row counts; 0 rows indicates a conflict.

### 8.4. Business Meanings That Are Not Truly Identical

If the new field changes semantics rather than just names—e.g., `name` is legal name while `displayName` is chosen nickname—indefinite dual-write is wrong. When semantics diverge, define explicit mappings and divergence timing rather than using a pure rename strategy.

## 9. Backfilling Large Datasets

Backfills can stress latency, disk I/O, replication lag, locks, caches, and normal DB operations.

### 9.1. Minimum Requirements

- **Idempotent:** rerunning does not corrupt data.
- **Bounded:** each pass caps records/bytes.
- **Restartable:** crashes resume without skipping rows.
- **Observable:** emits progress and error metrics.
- **Race-aware:** never overwrites valid fresher application writes.
- **Schema-aware:** uses version-accurate decoders/mappings.
- **Throttled:** respects production resource budgets.

### 9.2. Bounded PostgreSQL Batch Update

Example locking and updating a batch of unsynchronized rows in one statement:

```sql
-- PostgreSQL, invoked repeatedly on a controlled schedule.
WITH batch AS (
    SELECT id
    FROM users
    WHERE display_name IS DISTINCT FROM name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET display_name = u.name
FROM batch
WHERE u.id = batch.id
RETURNING u.id;
```

`SKIP LOCKED` avoids waiting on rows locked by other transactions. However, it can temporarily skip rows; a single batch returning 0 rows does not prove completion if other workers or locks exist.

If any v1 writer still runs, backfilled rows can quickly turn stale again. Coordinate writer-barrier windows and cutover gates together.

### 9.3. Rate Limiting

Configure:

- Rows per batch.
- Batches per second.
- Max concurrent backfill workers.
- Deadlines/timeouts.
- Pause thresholds when DB p95 or replica lag rises.
- Circuit breakers on high error rates.
- Checkpointing and recovery state.

Do not treat `500` as a universal batch size; benchmark on the real DB.

### 9.4. Backfill Is Not an Immutable Snapshot

While backfill runs, applications keep writing. Determine how data can change between read and write. For the rename example, backfilling after remaining writers dual-write both fields in one transaction lowers overwrite risks. For lossy conversions, use version guards or compare-and-swap protocols.

### 9.5. Consistency Checks

```sql
-- Illustrative discrepancy check after old writers stop.
SELECT COUNT(*) AS inconsistent_rows
FROM users
WHERE display_name IS DISTINCT FROM name;
```

This invariant holds **only while both fields are required to share identical semantics**. Once the new field diverges or writers stop updating `name`, this query ceases to be valid.

## 10. Stage Gates: Never Rely on Gut Feeling

| Transition gate | Minimum requirement |
| --- | --- |
| P0 → P1 | V1-compatible DDL; locks and rollback verified |
| P1 → P2 | New column exists across all needed DBs/replicas; v2 writers compatible |
| P2 → P3 | Zero **v1 writers** remain, including workers, crons, and queued commands |
| P3 → P4 | Backfill complete, consistency audit passes, v2 readers tested |
| P4 → P5 | Zero **v1 readers**, caches/consumers needing old field handled |
| P5 → Drop | V1 code rollback no longer needed and zero old dependencies remain |

Verify gates through deployment inventories, metrics, schema access logs, job registries, or operational telemetry.

### 10.1. Zero-Downtime Does Not Mean Zero Risk

Every stage can still fail due to replication lag, connections, or misunderstood schema contracts. Keep pause switches, flag rollbacks, restore procedures, and forward-fixes ready. Spreading steps across releases limits blast radius.

### 10.2. Switch Reads Only After Sufficient Backfill

When reader v2 begins preferring the new field, some records may lack backfill; falling back risks reading stale new values left by old writers. A safe pattern for this example is keeping v2 reading `name` throughout the v1-writer window, flipping to `display_name` only after the writer barrier and backfill complete.

## 11. Rollback and Backward Compatibility With Newly Written Data

Rolling back code does not roll back schemas.

```text
Deploy v2
  |
  v
v2 writes new field / new format
  |
  v
Bug detected
  |
  v
Rollback to v1 code
  |
  v
Can v1 still read/write remaining data?
```

### 11.1. Rollback During the Expand Phase

With `display_name` nullable and `name` preserved:

- V1 code can still read/write `name`.
- Records written by v2 still populate `name` and remain readable.
- You can pause v2 and leave the new column in place while investigating.
- Destructive down-migrations are unnecessary.

This is a key reason to **prefer application rollbacks over immediate DDL rollbacks**.

### 11.2. Rollback After Contract

Once `name` is dropped, v1 crashes if it queries that column. A down-migration may fail to restore lost semantics. At that stage, use forward-fixes, restores, or separately prepared rollback plans.

### 11.3. Distinguish Reversible vs. Lossy Migrations

Renaming a field with identical values can be inverted during a window. Yet changes like:

- Merging two fields into one.
- Rounding `Float64` down to `Float32`.
- Dropping unknown enum values.
- Reducing timestamp precision.
- Deleting raw events after aggregation.
- Replacing identifiers irreversibly.

can lose information. Data rollback requires backups/mappings/replay rather than assuming an inverse function always exists.

## 12. APIs: Version Wire Schemas, Not TypeScript Assertions

One database table can serve multiple API versions. Database schemas and public API schemas **do not have to change at the exact same time**. An adapter layer decouples them:

```text
Client v1 ──> API adapter v1 ──┐
                               ├─> Domain model ─> Storage
Client v2 ──> API adapter v2 ──┘
```

For example, public API v1 exposes `name`, while public API v2 exposes `displayName`. Internally, the application maintains one canonical model.

### 12.1. Stable Domain Model

```ts
type UserProfile = Readonly<{
  id: string;
  displayName: string;
}>;

type UserV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  name: string;
}>;

type UserV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  displayName: string;
}>;
```

These types describe the post-validation contract. They do not validate incoming network data on their own.

### 12.2. Validating `unknown` Inputs

```ts
function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; message: string };

function nonEmptyName(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim().length > 0 &&
    value.length <= 200;
}

function decodeUser(
  input: unknown
): DecodeResult<UserProfile> {
  if (!isRecord(input)) {
    return { ok: false, message: "Expected object" };
  }

  if (!nonEmptyName(input.id)) {
    return { ok: false, message: "Invalid id" };
  }

  if (input.schemaVersion === 1) {
    if (!nonEmptyName(input.name)) {
      return { ok: false, message: "Invalid v1 name" };
    }

    return {
      ok: true,
      value: {
        id: input.id,
        displayName: input.name
      }
    };
  }

  if (input.schemaVersion === 2) {
    if (!nonEmptyName(input.displayName)) {
      return {
        ok: false,
        message: "Invalid v2 displayName"
      };
    }

    return {
      ok: true,
      value: {
        id: input.id,
        displayName: input.displayName
      }
    };
  }

  return {
    ok: false,
    message: "Unsupported schemaVersion"
  };
}
```

This decoder permits extra properties while checking the discriminant and required fields. That is **one specific policy**, not a rule for all APIs. If an API must reject unknown fields for security or typo detection, add strict property validation.

### 12.3. Separating Encoding by Client Contract

```ts
function encodeUserV1(user: UserProfile): UserV1 {
  return {
    schemaVersion: 1,
    id: user.id,
    name: user.displayName
  };
}

function encodeUserV2(user: UserProfile): UserV2 {
  return {
    schemaVersion: 2,
    id: user.id,
    displayName: user.displayName
  };
}
```

A v2 server can serialize responses matching each client's requested version within the support policy. V1 clients should never be forced to receive v2 payloads without a matching decoder.

### 12.4. Testing Decoders and Encoders

```ts
function requireProfile(
  input: unknown
): UserProfile {
  const result = decodeUser(input);

  if (!result.ok) {
    throw new Error(result.message);
  }

  return result.value;
}

const user: UserProfile = {
  id: "U-01",
  displayName: "Ngọc"
};

const fromV1 = requireProfile(encodeUserV1(user));
const fromV2 = requireProfile(encodeUserV2(user));

if (
  fromV1.id !== user.id ||
  fromV1.displayName !== user.displayName ||
  fromV2.id !== user.id ||
  fromV2.displayName !== user.displayName
) {
  throw new Error("Round-trip contract mismatch");
}
```

This is a basic smoke check. Complete tests also cover malformed inputs, nulls/missing fields, unknown versions, Unicode, huge payloads, out-of-range values, and authorization rules.

### 12.5. Why Not Use `as UserV2`?

```ts
const data = JSON.parse(rawBody) as UserV2;
```

Type assertions perform zero runtime validation. If `rawBody` has `schemaVersion=1` or `displayName=null`, compile-time types offer zero protection. At untrusted boundaries, decode from `unknown`.

### 12.6. Not Every Payload Needs an Inline Version Number

Some APIs use `/v1` URLs, media types, or HTTP content negotiation instead of `schemaVersion` in bodies. What matters is that producers and consumers know **which contract applies**. In event logs, envelope discriminators are especially helpful because records may be stored and replayed years later.

## 13. Optional, Required, Null, and Default Across Versions

These cases carry distinct meanings:

```json
{}
```

```json
{ "displayName": null }
```

```json
{ "displayName": "" }
```

```json
{ "displayName": "Ngọc" }
```

If a new field is required in v2 while writer v1 knows nothing about it, adding a required constraint too early breaks writer v1.

### 13.1. A Plan to Make a Field Required

1. Add the field as nullable/optional without breaking old writers.
2. Update new writers to populate the field.
3. Backfill old records.
4. Verify zero writers remain omitting the field.
5. Verify zero null rows remain.
6. Only then enforce `NOT NULL` or required runtime validation per DB/app constraints.

### 13.2. Database Defaults Do Not Replace Domain Rules

Suppose you add `countryCode` defaulting to `"VN"`. That default is valid only if every legacy record genuinely belongs to `VN` under business rules. Otherwise, filling defaults silently corrupts data.

Kinds of defaults:

- **Technical default:** safe value defined by the contract.
- **Business default:** genuinely meaningful domain value.
- **Migration placeholder:** temporary "unknown" marker to remove before cutover.
- **Derived value:** computed from other fields under versioned rules.

Never pass off a placeholder as a business fact.

### 13.3. Missing vs. Null in JSON and SQL

In JSON, omitting a property differs from having the property set to `null`. In SQL, `NULL` represents unknown/absent in a fixed column. At boundaries, adapters define the mapping; never assume JavaScript `undefined`, JSON missing, and SQL `NULL` are always equivalent.

### 13.4. Renaming and Dual-Read Precedence

If a payload contains both `name` and `displayName` with differing values, readers need a policy:

- Reject as a conflict.
- Pick a clear source of truth by phase.
- Resolve using verified revisions/timestamps.
- Run mapping/repair jobs prior to acceptance.

An expression like `newField ?? oldField` does not prove the new value is fresher. Section 7 showed how the new field turns stale while old writers still run.

## 14. Event Schemas: New Producers and Old Consumers

Message queues stretch mixed-version windows beyond deployment duration. Stored v1 events can retry/replay weeks later while v2 producers emit new events.

### 14.1. Versioned Envelopes

```json
{
  "eventId": "evt-1024",
  "eventType": "UserDisplayNameChanged",
  "schemaVersion": 2,
  "occurredAt": "2026-12-01T10:00:00Z",
  "payload": {
    "userId": "U-01",
    "displayName": "Ngọc"
  }
}
```

The envelope helps consumers pick the right decoder. Yet a version tag alone does not teach consumer v1 how to understand v2.

### 14.2. Event Migration Strategies

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| Same event type, add optional field | Old consumers ignore new field if allowed | Strict decoders may fail |
| Separate v2 event type/version | Consumers pick decoder by version | More code paths and ops |
| Producer temporarily emits both v1/v2 | Serves both consumer groups | Risk of duplicate processing and extra traffic |
| Consumer v2 reads both v1/v2 | Replays historical data | Retains legacy decoders/migrations longer |
| Intermediary adapter | Translates v1 → canonical/v2 | Extra CPU and ops cost |

Never emit two equivalent business events simultaneously and expect consumers to handle them properly without idempotency keys or deduplication.

### 14.3. Idempotency and Retries

Under *at-least-once* delivery, a consumer may see an event multiple times. When migrations emit parallel v1 and v2 events with the same meaning, use a stable event ID or equivalence key to deduplicate per contract.

```text
Event identity: evt-1024
v1 representation → old consumer
v2 representation → new consumer

Same business action; must not be counted twice
if both reach the same consumer.
```

### 14.4. Dead-Letter Queues and Very Old Data

Before removing a v1 decoder, inspect:

- Main queue retention.
- Dead-letter queues.
- Retry backlogs.
- Event store/replay policies.
- Maximum supported consumer downtime.
- Backfill/data-repair tools still replaying v1.

If history requires replay, retain the v1 decoder inside a data-compatibility library even after applications stop emitting v1.

### 14.5. Transactional Outbox

When a DB change must emit an event:

```text
Database transaction:
  UPDATE users
  INSERT outbox(event data)
  COMMIT

Outbox dispatcher:
  read pending
  publish event
  mark delivered
```

The outbox closes the gap between DB updates and recording the intent to publish, yet publishers can still duplicate on retry. Consumers still need idempotency; it is not a system-wide exactly-once protocol.

## 15. API Gateways, Mobile Clients, and Uncontrolled Client Versions

Server rolling deployments may finish in one day; mobile apps or offline devices can run v1 for months.

### 15.1. Legacy Support Policies

Options:

- Keep `/v1` and `/v2` endpoints.
- Use content negotiation with versioned media types.
- Use v1 ↔ internal domain adapters.
- Announce sunset dates and return graceful errors.
- Reject obsolete clients under a communicated plan instead of silently misparsing.

### 15.2. Offline Writes and Multi-Day Sync

An offline app may queue commands under schema v1. When reconnecting to server v2, the server must:

1. Identify payload version.
2. Decode under the v1 contract.
3. Validate current authorization and domain rules.
4. Normalize/migrate into current command models.
5. Check conflicts against newer server revisions.
6. Execute idempotently and return explicit status.

Never blindly apply stale commands if business rule changes have rendered them invalid.

### 15.3. Do Not Let Old Storage Dictate Old APIs

A v1 endpoint can read from the new DB schema via an adapter; you do not need to freeze old SQL schemas for the entire lifetime of v1 clients. Separate public contract versions from storage versions to keep evolving the backend.

## 16. Caches and Secondary Indexes Must Participate in Rollouts

A cache may hold v1 objects while v2 code expects v2 shapes.

### 16.1. Versioned Cache Keys

```text
user-profile:v1:U-01
user-profile:v2:U-01
```

Version namespaces isolate differing layouts, preventing v2 readers from decoding old objects as v2. Considerations include:

- Cache duplication increases retained memory.
- Writing a user must invalidate all related version keys.
- TTLs must be short enough or paired with explicit migration.
- Old readers must read their matching namespace.
- Cache stampedes when all v2 keys start cold.

### 16.2. Adapters Reading Old Caches

A v2 reader can decode v1 caches and normalize, provided you define:

- Is conversion lossless?
- Should converted entries be written back as v2?
- Are version tokens stored in keys or values?
- How are stale entries from mixed-version writes handled?
- How long are old cache decoders retained?

Never simply rename cache keys and expect existing values to update.

### 16.3. Search Indexes, Materialized Views, and Replicas

Altering DB tables does not automatically update search indexes, materialized views, or analytics marts. Ensure:

- Versioned data pipelines / CDC consumers.
- Reindexing or backfilling new indexes.
- Checking row counts, checksums, or invariants.
- Bounding maximum acceptable lag.
- Cutting over reads only after new indexes are complete and current.

A system reading the DB accurately yet serving stale search indexes is still a cross-version data bug.

## 17. Long-Running Jobs, Crons, and Queued Payloads

V1 API instances may all be gone while v1 jobs still execute:

- Workers holding in-memory jobs not yet restarted.
- Schedulers emitting commands in old payloads.
- Retries reloading serialized v1 tasks.
- Batch imports using legacy binaries or CSV templates.
- Admin scripts querying tables directly and writing old fields.
- CDC connectors configured for schema v1.

### 17.1. Inventory Every Write Path Before Cutover

List:

| Write path | Owner | Code/schema version | Switched? |
| --- | --- | --- | --- |
| API instances | Backend | v1/v2 | Per deployment inventory |
| Queue workers | Background | v1/v2 | Per worker heartbeat |
| Crons | Scheduler | v1/v2 | Per scheduler config |
| Import tools | Data ops | Legacy/current | Per pipeline version |
| Admin console | Internal UI | v1/v2 | Per release |
| External integrations | Partners | Contract version | Per agreed window |

Checking "all new pods are Ready" does not guarantee zero legacy scripts or external writers remain.

### 17.2. Long-Running Transactions

A transaction started under v1 code may commit after v2 deploys. Establish barriers for:

- In-flight transactions.
- Pending write requests.
- Queued jobs with old-only semantics.
- Retries after transient failures.
- Consumer lag and CDC streams.

Flipping read paths too early causes rare, hard-to-reproduce heisenbugs.

## 18. Database Migrations and Availability

Syntactically valid SQL migrations can still hurt availability.

### 18.1. Locks and Rewrites

Depending on the engine, operations like:

- Adding columns.
- Adding defaults.
- Changing column types.
- Creating indexes.
- Creating or validating constraints.
- Dropping columns/tables.

can acquire locks or rewrite/copy table data. Always inspect the execution plan for your exact DB/version and benchmark on representative data beforehand.

### 18.2. Minimizing Impact

- Separate DDL from data backfills.
- Use concurrent/online index creation when supported by the DB.
- Add constraints via strategies that do not break old writers.
- Backfill in throttled batches.
- Set lock/statement timeouts.
- Monitor replication lag, disk I/O, DB CPU, and p95 query latency.
- Have clear pause and rollback actions per phase.

**Never open a single transaction updating millions of rows just to keep a migration script short.**

### 18.3. Never Assume Renaming Is Safe Because It Is Metadata-Only

Column renames can be fast in DB metadata, yet v1 code still queries the old name and fails immediately. Cheap DB CPU does not mean safe during rolling deploys.

### 18.4. Read Replicas

Systems with read replicas apply DDL and data updates with replication lag. If v2 apps query a replica that has not received the new column yet, queries fail or read unbackfilled data. Deploy gates must account for real topology: primary, replicas, analytics readers, and caches.

## 19. DOP: Keep One Validated Domain Model, Multiple Version Adapters

Data-oriented design avoids scattering multiple wire schemas across systems:

```mermaid
flowchart TD
  A["Wire v1 JSON"] --> D1["Decoder v1"]
  B["Wire v2 JSON"] --> D2["Decoder v2"]
  C["Snapshot v3 binary"] --> D3["Decoder v3"]
  D1 --> E["Validated domain model"]
  D2 --> E
  D3 --> E
  E --> F["Batch systems / ECS / analytics"]
```

### 19.1. Keep Computation Code Free of Legacy DTOs

Avoid making simulation systems process:

```ts
function updateUser(
  input: UserV1 | UserV2
): void {
  // Every system branches on schemaVersion itself.
}
```

Instead, decode/normalize at boundaries and pass validated `UserProfile` to systems. When v3 arrives, mostly update adapters without touching hot processing loops.

### 19.2. A Version Field Is Not Business State

`schemaVersion=2` describes payload shape, not whether a customer finished onboarding or verified their account. Never substitute schema version for domain status.

### 19.3. Immutable Snapshots and Ownership

When multiple reader versions read one snapshot:

- Never mutate a snapshot still read by other consumers.
- Carry explicit revisions/epochs to detect stale data.
- Decoders construct or hold views with published lifetimes.
- Never recycle buffers while consumers retain views.
- With mutable stores, provide appropriate transaction/snapshot isolation.

A complete data contract includes **when bytes/records remain valid**, not just field lists.

## 20. Layouts, ECS, and Snapshots Across Version Upgrades

Schema evolution applies to component storage as well:

```ts
type PositionV1 = Readonly<{
  entityId: string;
  x: number;
  y: number;
}>;

type PositionV2 = Readonly<{
  entityId: string;
  xMeters: number;
  yMeters: number;
  coordinateSystem: "world";
}>;
```

If units or coordinate systems change, write an explicit converter. Renaming fields alone never proves values match.

### 20.1. Runtime Handles and Persistent IDs

In ECS, entity handles like `(index, generation)` can be recycled or differ when loading a new world. Long-lived save/replay snapshots usually need persistent entity IDs or explicit mappings/epochs under contract. Never serialize raw slot indices as durable identities.

### 20.2. SoA Columns and Binary Layouts

A snapshot saving raw `Float32Array` columns must specify:

- Whether count and capacity are distinguished.
- Field ordering and endianness.
- Whether numeric widths changed across versions.
- Whether optional components use masks.
- How dense row indices map to entity IDs.
- Whether deleting components mid-encode creates inconsistent snapshots.

When schemas move from 2D to 3D or add rotation, old readers must not interpret new data at the old stride. Use versioned serializers/decoders or adapters.

### 20.3. Backward Compatibility and SIMD

A SIMD-friendly representation may require SoA/typed arrays, yet converting v1 JSON DTOs into SoA incurs packing/copying costs. Measure end-to-end conversion costs while both versions coexist, not just the new SIMD loop.

## 21. Performance and Memory During Transition Windows

Mixed-version windows typically **consume more resources temporarily** than the steady state:

| Activity | Potential cost increase |
| --- | --- |
| Keeping both old/new columns | Disk/storage and index overhead |
| Dual-write | CPU, WAL/logs, replication bytes |
| Backfill | Read/write I/O, locks, buffer pool pressure |
| Two decoders | Binary size, testing, memory footprint |
| v1↔v2 adapters | Conversion CPU, intermediate allocations |
| Coexisting v1/v2 caches | Retained memory and lower hit rates |
| Holding v1/v2 messages simultaneously | Queue bytes and retry complexity |
| SoA packing for new readers | Temporary buffers and copies |
| Rebuilding search indexes | Index build CPU, disk, and lag |

### 21.1. Do Not Optimize by Breaking Contracts

Stopping `name` writes saves I/O, yet while v1 readers run, that is a bug. Drop dual-write only when contract gates pass.

### 21.2. Measure by Phase

Keep a P0 baseline and compare:

- P1: DDL/index overhead.
- P2: dual-write CPU/WAL/query p95.
- P3: backfill throughput, replica lag, peak I/O.
- P4: new reader performance.
- P5: storage and cost savings post-contract.

### 21.3. Memory During Migration

A migration holding old DTOs, new DTOs, and serialized bytes at once can spike memory. For millions of rows, process in bounded batches with streaming/backpressure instead of materializing the whole dataset in RAM.

### 21.4. Check Arithmetic When Changing Types

Changing numbers to `Float32Array` or `uint32` risks precision loss or overflow. For money, IDs, and timestamps, verify integer bounds, scales, and units before migrating. Silent conversion loss cannot be excused by both versions "being readable."

## 22. Observability and Feature Flags for Mixed-Version Rollouts

Safe rollouts require visibility into who reads/writes what and which phase data is in.

### 22.1. Recommended Metrics

- API/worker instance shares by release version.
- Reads/writes by field/schema version where observable.
- Proportions of v1/v2 messages produced and consumed.
- DLQ/retry counts/lag and consumer offsets.
- Unbackfilled row counts, conflicts, and invariant violations.
- Read/write latency by code version.
- Error rates from unknown fields/versions.
- Cache hit rates by v1/v2 namespace.
- DDL lock waits, DB CPU/I/O, and replica lag.
- Data corrections and rollback/replay incidents.
- Peak memory, GC, and bytes in flight during conversion.

Never log payloads with sensitive data just to count versions. Log sanitized metadata, schema versions, counts, and error paths.

### 22.2. Bounded Feature Flags

Example phase flags:

```text
enableDualWrite=true
readSource=legacy
enableBackfill=true
readSource=new
enableLegacyResponseAdapter=true
allowLegacyWriter=false
```

These are illustrative flag names, not a ready-made config. Flags require coordination rules; enabling incompatible flags simultaneously can break consistency.

### 22.3. Do Not Flip Reads by Percentage Before Data Is Consistent

Canarying `read-from-new` to 1% of traffic is safe only when that 1% has guaranteed valid data or reliable rollback/fallback. If v1 writers still write old-only and leave new fields stale, canary users still receive wrong data. Feature flags do not replace data-readiness gates.

### 22.4. Kill Switches and Rollback Plans

When divergence exceeds thresholds:

- Halt cutover.
- Flip readers back to the legacy source while still safe.
- Pause heavy backfills or fix buggy logic.
- Never drop fields during an incident.
- Keep data-detection/recovery tools handy.
- Assess whether new writers emitted data old code cannot understand.

## 23. Compatibility Testing: Exercise All Reader/Writer Pairs

A test suite running only v2 against a fresh database misses rolling-deployment bugs.

| Writer | Reader | Expected state |
| --- | --- | --- |
| v1 | v1 | Works as baseline |
| v1 | v2 compatibility | Reads old source, ignores stale new field |
| v2 dual-write | v1 | V1 sees updated old field |
| v2 dual-write | v2 | Reads accurately per current phase |
| v1 update after v2 | v2 compatibility | V2 sees latest update on old source |
| v2 post-backfill | v2 new-read | Zero nulls/mismatches |
| v2 new-only | active v1 reader | **Forbidden** |
| Long-stored v1 event | v2 consumer | V1 decoder still active |
| v2 event | v1 consumer | Allowed only if contracted |
| Unknown-version event | Any decoder | Reject or handle per explicit policy |

### 23.1. Test Layers

1. Unit: codecs, domain conversions, defaults, and migration functions.
2. Contract: versioned producer/consumer contracts, unknown fields, nulls, enums.
3. Integration: v1/v2 APIs and v1/v2 workers hitting test DBs/queues together.
4. Migration: data from old schemas stepping through expand/backfill/contract.
5. End-to-end: clients, APIs, caches, workers, and persistence with mixed versions.
6. Fault injection: retries, process crashes, DB lag, partial failures, and rollbacks.

### 23.2. Essential Fixtures

- Records with old fields only.
- New records writing both fields.
- Records with null new fields.
- **Stale** records: old field is newer than new field.
- Records where old/new fields diverge or conflict.
- Stored v1 events, v2 events, unknown versions.
- Unicode, boundary integers, and null/missing cases.
- Concurrent updates, duplicate events, and rollbacks after v2 writes.

**Tests generating data solely with v2 code miss production quirks left by v1 writers.**

## 24. Simulating Stale-Field Bugs in TypeScript

This model illustrates why reading the new field whenever non-null breaks while old writers remain active.

### 24.1. Row and Two Writers

```ts
type StoredUserRow = Readonly<{
  id: string;
  name: string;
  displayName: string | null;
  revision: number;
}>;

function writeV1(
  row: StoredUserRow,
  newName: string
): StoredUserRow {
  // V1 is unaware of displayName.
  return {
    ...row,
    name: newName,
    revision: row.revision + 1
  };
}

function writeV2Dual(
  row: StoredUserRow,
  newName: string
): StoredUserRow {
  return {
    ...row,
    name: newName,
    displayName: newName,
    revision: row.revision + 1
  };
}

function backfillFromLegacy(
  row: StoredUserRow
): StoredUserRow {
  return {
    ...row,
    displayName: row.name
  };
}
```

This is a **sequential** in-memory simulation, not a substitute for DB transactions, isolation, or optimistic concurrency.

### 24.2. Phase-Specific Readers

```ts
function readLegacy(row: StoredUserRow): string {
  return row.name;
}

function readV2Mixed(row: StoredUserRow): string {
  // V1 writers still run: old field is the authoritative source.
  return row.name;
}

function readV2Cutover(row: StoredUserRow): string {
  if (row.displayName === null) {
    throw new Error("Row not yet backfilled");
  }
  return row.displayName;
}
```

### 24.3. Testing a Mixed-Version Sequence

```ts
function assertSame(expected: string, actual: string): void {
  if (expected !== actual) {
    throw new Error("Mismatch: " + expected + " / " + actual);
  }
}

let row: StoredUserRow = {
  id: "U-01",
  name: "Mai",
  displayName: null,
  revision: 1
};

// Writer v2 writes both columns; old reader still works.
row = writeV2Dual(row, "Lan");
assertSame("Lan", readLegacy(row));

// A lingering v1 writer performs an old-only update.
row = writeV1(row, "Hà");

if (row.displayName === row.name) {
  throw new Error("Test must produce a stale state");
}

// During mixed window v2 reads old source and gets right answer.
assertSame("Hà", readV2Mixed(row));

// After blocking all v1 writers, backfill.
row = backfillFromLegacy(row);
assertSame("Hà", readV2Cutover(row));

// V2 keeps dual-writing while old readers remain.
row = writeV2Dual(row, "Ngọc");
assertSame("Ngọc", readLegacy(row));
assertSame("Ngọc", readV2Cutover(row));
```

A fallback `displayName ?? name` would have returned `"Lan"` instead of `"Hà"` once the v1 writer updated. **Non-null does not mean latest.**

### 24.4. Property-Based Testing Across Phases

Generate sequences of `writeV1`, `writeV2Dual`, `readLegacy`, and `readV2Mixed` prior to the writer barrier; past the barrier, allow only `writeV2Dual` and `backfill`. Once the new field is consistent, enable `readV2Cutover`.

Test two sets:

- **Allowed sequences** always uphold invariants.
- **Forbidden sequences** (e.g., v1 writes past barrier) are blocked or alerted.

Rollback tests must include rows/events created by v2, not just v1 fixtures.

## 25. Deployment Strategies: Rolling, Canary, Blue-Green

### 25.1. Rolling

A subset of v1 and v2 instances run concurrently. Shared DBs, queues, and caches must support compatible combinations until all old instances, workers, and jobs finish.

### 25.2. Canary

Routes a small slice of traffic to v2 for observation. Canarying limits blast radius yet **cannot fix stale data** if v1 writers remain or caches are unmigrated.

### 25.3. Blue-Green

Two environments run side by side or swap for rollback. If sharing a DB, maintain compatibility; if using separate DBs, design synchronization, cutover, and split-brain prevention between independent writers.

### 25.4. Shadow Reads

Read both old and new sources to compare outputs while returning responses solely from the old source:

```text
Request
  |-- old read → primary response
  └-- new read → compare metrics, zero side effects committed
```

This catches mismatches before cutover, at the cost of extra DB load and time-of-check races if data mutates between reads. Run within a consistent snapshot transaction or align by revision when needed.

### 25.5. Feature Flags

Flags decouple code deployment from enabling read-new or write-new. Ensure:

- Valid flag ordering.
- Access controls and audit logs on flag edits.
- Kill switches.
- Code versions recognizing each flag.
- Deadlines to clean up flags post-contract.

Never run a 1% random canary against unready schemas; 1% of users still get corrupted data.

## 26. Two Examples Beyond Simple Renames

### 26.1. Changing Monetary Type and Units

Suppose v1 uses `amountVnd` and v2 moves to `amountMinor`. You cannot blindly apply `amountMinor = amountVnd * 100` without clearly defined currency/scale rules.

Specify:

- Currency code and minor-unit scale.
- Scale, rounding rules, and integer domain.
- Whether `BigInt` or a decimal library is needed.
- How old data missing currency is handled.
- Which v1 readers/writers still use the old field.
- Whether conversions risk precision loss or overflow.

Switching `number` to `Float32Array` can lose precision; never label it compatible if monetary contracts require exactness.

### 26.2. Adding Enum Value `PAUSED`

V1 knows `NEW`, `RUNNING`, `DONE`; v2 adds `PAUSED`. If v1 uses exhaustive switching, new messages can be rejected or misrouted.

Options:

- Do not emit `PAUSED` until all consumers support it.
- Use versioned events.
- Add unknown handling per domain policy.
- Use tested translation adapters.

Never coerce `PAUSED` to `RUNNING` just to keep old readers from crashing if the two states differ semantically.

## 27. Go/No-Go Runbook

| Phase | Action | Observation | On failure |
| --- | --- | --- | --- |
| Inventory | Catalog read/write paths and versions | Are all dependencies covered? | Halt plan |
| Expand | Add compatible schema | DDL locks, errors, replicas | Keep old schema, fix migration |
| Deploy compatible v2 | V2 reads old; writes both | Error rates, write coverage | Roll back v2 code |
| Writer barrier | Zero old-only writers left | Pod/job/cron/queue inventory | Hold cutover |
| Backfill | Update in batches | Invariants, DB p95, replica lag | Pause/throttle |
| Consistency gate | Audit new data | Mismatches per policy | Repair, hold read-new |
| Read cutover | V2 reads new field | Shadow diffs, p95, cache | Flip back to old if safe |
| Reader barrier | Zero v1 readers left | Metrics/API compatibility | Keep dual-write |
| Contract | Stop old-write, drop old schema | Audits, backups, rollback path | Forward-fix if dropped |

### 27.1. Stop Conditions

Do not advance to the next step if:

- Any v1 writer remains, even a rare cron job.
- Queued retries can still trigger old-only writes.
- New fields are inconsistent or replicas lag behind.
- Current consumers cannot read retained v1 messages.
- DB p95/lag exceeds operational bounds.
- No safe return path exists.
- Partner/client dependencies on the old field remain unknown.

### 27.2. Technical Completion Differs From Domain Completion

Backfilling 100% of rows does not prove business values are right: still verify totals, relationships, uniqueness, revisions, permissions, nulls, and query outputs. When migration changes field meaning, never check merely whether two columns match.

## 28. Anti-Patterns and Consequences

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Rename/drop field immediately on v2 deploy | V1 queries/workers fail | Expand–migrate–contract |
| V2 reads new field while v1 writers remain | Null/stale reads | Phase-based read precedence |
| Fallback `new ?? old` without freshness checks | Reads stale non-null values | Writer barrier + consistency gate |
| Add NOT NULL before v1 writers are retired | V1 inserts fail | Nullable → backfill → constraint |
| Cross-DB dual-write without outbox/idempotency | Partial commits, duplicate events | Transactional outbox + idempotency |
| Backfill entire table in one transaction | Locks, WAL/replica lag | Batches, throttling, checkpoints |
| Measure only % of v2 pods | Misses crons, external writers, DLQs | Inventory every read/write path |
| Delete v1 decoders right after v2 producers ship | Replays/old jobs break | Retention-aware decoder support |
| Couple API version to DB version | Locks clients and storage together | Versioned adapters |
| Test only v2 happy paths | Misses mixed-version bugs | V1/v2 test matrix |
| Use TS assertions instead of runtime checks | Broken payloads pass compile time | Decode from `unknown` |
| Change enums without preparing old consumers | Unknown states crash or misbehave | Consumer-first rollout |
| Omit schema version from cache keys | Mis-decodes old cached objects | Namespacing/invalidation |
| Roll back code after dropping fields | Old code crashes | Contract gate / forward-fix |
| Optimize only v2 steady-state memory | Backfill/dual-write spikes memory | Per-phase resource budgets |

## 29. Practice Exercises

### Exercise 1 — Compatibility Matrix

API v1 understands only `name`. API v2 begins emitting only `displayName`. List all four `reader v1/v2 × writer v1/v2` cells, mark which fail, and fix the rollout contract.

### Exercise 2 — Stale New Field

A table holds `name="Mai"` and `display_name="Mai"`. Writer v1 updates `name="Lan"` without touching the new column. Reader v2 uses `display_name ?? name`. What is returned? Why is it wrong? Propose a safe read source for the mixed-writer phase.

### Exercise 3 — Adding a Required Field

You want to add `timezone TEXT NOT NULL` to a table written by timezone-unaware v1 writers. Design the expand, backfill, writer barrier, and constraint steps. When is a default valid, and when is it business-wrong?

### Exercise 4 — Large DB Migration

A 100-million-row table needs a new column computed from old data. Why avoid one giant transaction? Propose batch size/throttling/checkpointing/metrics and concurrent-write handling.

### Exercise 5 — Dual-Write and Events

A service updates the DB and then emits `UserUpdated`. The DB commits, then publishing hits a network error. What state is data in? Explain transactional outbox and why consumers still need idempotency.

### Exercise 6 — API v1/v2 Decoder

Write a decoder taking `unknown`, supporting v1 `name` and v2 `displayName`, and returning `{id, displayName}`. Show how to reject unknown versions and malformed payloads.

### Exercise 7 — New Enum Value

V2 adds `PAUSED` while v1 workers support only `NEW|RUNNING|DONE`. Can `PAUSED` be emitted during a rolling deploy? Propose consumer-first or versioned-event sequencing.

### Exercise 8 — Offline Clients

A v1 mobile app queues an offline command and syncs six weeks later. The server runs only v2, and permission/status rules have changed. Which steps must the server run? Should every legacy command auto-apply?

### Exercise 9 — Cache Versioning

Cache v1 stores `{id,name}`; v2 uses `{id,displayName}`. Design key namespacing, TTL/invalidation, compatibility adapters, and when v1 decoders can retire.

### Exercise 10 — Rollback After Contract

After dropping `name`, v2 hits a severe bug and ops wants to roll containers back to v1. Why isn't container rollback enough? Give at least two recovery/forward-fix options.

### Exercise 11 — Phase Testing

Design tests for: v1 writes → expand → deploy v2 dual-write → v1 writer update → writer barrier → backfill → new reader cutover → old reader barrier → contract. List invariants at three key milestones.

### Exercise 12 — DOP, Layout, and Memory

A service migrates v1 JSON into v2 SoA/typed arrays for ECS while still serving v1 JSON to old clients. Which costs increase during the mixed-version phase? Why is benchmarking only the v2 SIMD loop insufficient?

### Exercise 13 — Metrics-Driven Release Gates

Metrics show 99.9% of pods run v2, yet a nightly v1 cron exists, 20,000 v1 messages sit in the DLQ, and 50 rows remain unbackfilled. Can you switch reads to the new field and drop the old one? List every missing condition.

### Exercise 14 — Unit and Precision Changes

V1 stores integer `amountVnd`; v2 stores `amountMinor` scaled by currency. Define the conversion contract, overflow/loss detection, and rollout order preventing old readers from misinterpreting values.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Reader v1/writer v1 works. Reader v2/writer v2 works if understanding the new format. Reader v1/writer v2 breaks because `name` is gone; reader v2/writer v1 fails if reading only `displayName`. Keep the old field/versioned adapters and let decoder v2 read old data prior to contraction.

**Exercise 2.** The expression returns `"Mai"` because the new field is non-null, whereas the latest write from v1 was `"Lan"`. During mixed-writer phases, v2 should read the old field rather than preferring the new field. Switch only after v1 writers stop and backfill/consistency gates pass.

**Exercise 3.** Add nullable `timezone`; update v2 writers to populate it; block old writers; backfill with accurate data; check zero nulls/consistency; only then add `NOT NULL`. Defaults work only when backed by genuine business rules, never placeholders disguised as truth.

**Exercise 4.** One giant transaction swells locks, WAL, and replica lag and hinders recovery. Use bounded batches, idempotency/checkpoints, throttling on DB p95/lag, concurrent-write guards, and coverage/mismatch checks. Never assume "batch returned 0" means done when using `SKIP LOCKED` alongside other workers.

**Exercise 5.** DB updated without an emitted event. Outbox writes data changes and publish intent in one DB transaction while a dispatcher retries publishing. Publishing can still duplicate, so consumers deduplicate idempotently by event ID.

**Exercise 6.** Use `isRecord`, validate `schemaVersion`, `id`, and per-version fields; return `{id, displayName}` only post-validation. Never cast `unknown as UserV2`; reject unknown versions or route to supported converters.

**Exercise 7.** Never emit `PAUSED` to v1 workers lacking a handling policy. Upgrade all consumers first before enabling new producer values, or emit versioned events with tested adapters. Never arbitrarily map `PAUSED` onto another status.

**Exercise 8.** Identify command version, decode/validate, normalize, check current permissions, revision/conflicts, domain rules, and idempotency, then return explicit status. Old commands may be expired or violate new rules and must not auto-apply blindly.

**Exercise 9.** Use `user:v1:<id>` and `user:v2:<id>` or versioned envelopes; invalidate both on user edits and track hit rates/sizes. Retire v1 decoders only once TTL/retention and all old readers no longer need them, or reliable migration exists.

**Exercise 10.** V1 queries the dropped column and crashes. Forward-fix v2 or restore compatible schema/data via prepared backups/migrations. Down-migrations can lose data; verify rather than rolling back blindly.

**Exercise 11.** Before writer barrier, v2 readers read `name`. After writer barrier + backfill, `name === display_name` per rename semantics. Before contraction, zero readers/writers depend on the old field; test that forbidden paths fail after each barrier.

**Exercise 12.** Extra costs include decode/normalize/pack CPU, temporary buffers, holding JSON/SoA simultaneously, dual-writes, GC, peak memory, v1/v2 caches, and re-serialization. End-to-end benchmarks including v1/v2 clients and p95/peak memory reveal the real cost.

**Exercise 13.** Not safe: the v1 cron can still write old-only, DLQ messages need matching decoders/workers, and 50 rows lack migration. Retire all old writers, drain/handle backlogs per retention, finish backfill/audits, and only then cut over reads—while waiting for old readers and rollback windows to clear before dropping.

**Exercise 14.** Define currency/scale/rounding/range/overflow policies with lossless mapping or controlled error bounds. Add the new field, retain v1 adapters, backfill, verify monetary totals, and drop the old field only once old consumers are gone—avoiding ambiguous float conversions.

</details>

## 30. Multi-Version Deployment Checklist

### 30.1. Contract Discovery

- [ ] Inventoried all readers/writers: APIs, workers, crons, imports, external integrations.
- [ ] Inventoried DB rows, caches, queues, DLQs, backups, snapshots, offline mobile apps.
- [ ] Explicit compatibility matrix for all versions permitted to coexist.
- [ ] Separate versioning for app releases, databases, APIs/events, and caches.
- [ ] Canonical domain model and decoders accepting `unknown` inputs.
- [ ] Specified null/missing/default/enum/precision/unit rules.
- [ ] Support policy for legacy clients and retained event versions.

### 30.2. Expand and Migrate

- [ ] Schema expansion does not break running writers/readers.
- [ ] New nullability/defaults grounded in business rules.
- [ ] V2 code switches read sources strictly per phase and invariants.
- [ ] Dual-writes share one transaction where possible, or use outbox across boundaries.
- [ ] Writer barrier covers crons, retries, and long-running jobs.
- [ ] Backfill is bounded, idempotent, restartable, and monitored.
- [ ] Clear concurrency, revision, and lost-update policies.
- [ ] Checks for nulls, mismatches, and domain correctness.
- [ ] Controls for DDL locks, WAL, replica lag, and query latency.

### 30.3. Cutover and Contract

- [ ] All readable rows and replicas satisfy invariants.
- [ ] Read-new uses appropriate canary/shadow comparisons.
- [ ] Kill switch ready to revert to read-old while safe.
- [ ] Reader barrier verified; zero legacy readers remain dependent.
- [ ] Cache namespaces and message retention handled.
- [ ] V1 rollback window expired or restore path verified.
- [ ] Schema drop isolated in its own step with backups and runbooks.
- [ ] Migration decoders needed for replays/archives remain intact.

### 30.4. Testing and Performance

- [ ] Tested `reader v1/v2 × writer v1/v2`.
- [ ] Fixtures cover stale, null, missing, unknown-version, and malformed cases.
- [ ] Tested mixed deploys, interrupted backfills, and rollbacks.
- [ ] Tested data consistency under concurrent writes/retries.
- [ ] Measured read/write p95, DB load, and replica lag per phase.
- [ ] Measured memory/GC and pack/copy/serialization overhead during dual layouts.
- [ ] Metrics for versions, legacy accesses, DLQs, and backfill progress.
- [ ] Quantitative go/no-go criteria and clear owners.

## 31. Glossary and Conclusion

- **Schema evolution:** changing data structures and semantics over time.
- **Mixed-version deployment:** multiple application versions running simultaneously.
- **Reader/writer compatibility:** ability of a reader to interpret data written by a different writer version.
- **Expand:** adding new schema structures while keeping compatibility with old code.
- **Migrate/backfill:** converting existing records into the new representation.
- **Contract:** removing old schema elements once all dependencies end.
- **Dual-write:** writing both old and new representations during a transition window.
- **Dual-read:** supporting multiple representations when reading; requires freshness/precedence rules.
- **Cutover:** moment primary readers/writers switch to the new representation.
- **Writer barrier:** verification gate confirming zero old-only writers remain.
- **Reader barrier:** verification gate confirming zero readers still require the old schema.
- **Idempotency:** repeating an operation without duplicating invalid business effects.
- **Transactional outbox:** recording event publish intent in the same DB transaction as data updates.
- **CDC:** Change Data Capture, propagating data changes via logs/streams.
- **Canary/rolling/blue-green:** code rollout strategies with varying version coexistence profiles.
- **Feature flag:** toggle enabling/disabling deployed code behavior.
- **Shadow read:** running the new read path for comparison without serving it as primary output.
- **DLQ:** Dead-Letter Queue holding failed or unprocessable messages.
- **Schema version:** payload structural contract identifier; not business state.
- **Domain model:** normalized and validated internal data.
- **Retention:** duration old data, messages, or client versions must remain supported.
- **Rollback:** reverting to a supported state; not always merely swapping code images.
- **Compatibility matrix:** table specifying which reader/writer pairs must work.
- **DOP:** Data-Oriented Programming, designing around data shapes, lifecycles, and flows.

**Conclusion:** Deploying multiple application versions over shared data is a **time-aware reader/writer compatibility protocol**. The safe approach is expanding schemas first, deploying compatible adapters, enforcing writer barriers, backfilling and reconciling, gating reader cutover, and contracting only after old readers vanish and rollback windows close. Throughout every phase, watch DBs, queues, caches, offline clients, snapshots, and batch pipelines. Measure CPU, memory, and latency without trading off correctness for cost. A deployment is truly finished only when both stored data and every supported consumer speak the same contract.

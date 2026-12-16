# Handling Concurrency with Optimistic Locking, Versioning, and Conflict Checking

## 1. Why Can Multiple Valid Requests Still Produce Wrong Data?

A learner uses two devices to edit a **weekly study plan**. Each plan stores target study days, a note, and a *version* number.

Initially, the database stores:

```text
plan_id       = plan-17
learner_id    = learner-7
weekly_target = 3
note          = "Review Dependency Rule"
version       = 4
```

Devices A and B both load **version 4**. A changes the target to **5 days/week**. Almost simultaneously, B changes it to **2 days/week**. Both send well-formed requests, both are authenticated, and both are authorized to edit the plan.

If the system merely runs `UPDATE study_plans SET weekly_target = ... WHERE plan_id = ...`, the outcome depends on which request writes last. A can receive a success response and then watch its change vanish when B overwrites it. This is a **lost update**: a completed change is silently erased by an operation acting on stale data.

| Time | Device A | Device B | Database |
| --- | --- | --- | --- |
| T0 | Loads plan v4 | Loads plan v4 | Target 3, v4 |
| T1 | Edits to 5 | Edits to 2 | Unchanged |
| T2 | Sends update 5 | — | 5, still overwritable |
| T3 | — | Sends update 2 | 2; A's change lost |

**Optimistic locking** (optimistic concurrency control) prevents silent overwrites by attaching to each change **the data version the editor observed**, and checking that version **atomically at write time**.

In Clean Architecture, this is not merely SQL syntax. It is a **consistency commitment at the storage boundary** that the use case requires to protect business behavior. Entity/domain expresses valid changes; application handles versions and conflict results; the persistence adapter implements conditional writes; controller/presenter communicates conflicts to the user per protocol.

> **Key thesis:** Reading the version and checking it with an `if` statement in the application **is not enough**. The condition `version = expectedVersion` must sit inside the **same atomic write operation**, or a transaction mechanism with equivalent guarantees. When the condition fails, never report success or silently overwrite newer data.

## 2. What Is Optimistic Locking Really?

The optimistic approach assumes **conflicts are relatively infrequent**: most users can read and edit without holding long-lived locks; the system verifies at commit time.

A typical update lifecycle:

1. Read the record along with `version = 4`.
2. The user or use case prepares a change based on v4.
3. Apply domain validation to the new values.
4. Issue a **compare-and-swap (CAS)** command: "update only if current version is still 4."
5. If the update succeeds, persist `version = 5` and return the new version.
6. If no record matches the condition, report **conflict** or reload to classify per contract; never overwrite by default.

```mermaid
flowchart TD
    A["Read snapshot + version"] --> B["Prepare valid change"]
    B --> C{"Atomic write<br/>WHERE version = expected?"}
    C -->|Match, 1 row| D["Commit new state<br/>version = version + 1"]
    C -->|No match, 0 rows| E["VERSION_CONFLICT"]
    E --> F["Reload data and handle conflict"]
    F --> G{"Can safely reapply?"}
    G -->|Yes and retry permitted| B
    G -->|User choice needed| H["Show latest changes<br/>prompt to review/merge"]
```

**Optimistic locking** does not mean the database uses zero locks: the DB may use row locks/MVCC to execute the atomic `UPDATE`. It means the application **does not hold a long-lived business lock from when the user opens a form until they click Save**.

### 2.1. Three Easily Confused Concepts

| Concept | Main Guarantee | Does Not Automatically Guarantee |
| --- | --- | --- |
| **Optimistic version check** | Detects that a record changed since the version you read | Correctness of invariants spanning multiple records |
| **Database transaction** | Promises atomicity of changes inside the same transaction | That concurrent transactions never violate business rules under every isolation level |
| **Isolation level / MVCC** | How transactions observe and coordinate concurrent changes | That an HTTP client submitting an old form does not overwrite newer data |

A database can have MVCC and default transactions yet still fail to protect against **a user keeping a form open for 10 minutes** and sending an `UPDATE` without a version check. Conversely, `UPDATE ... WHERE version = ?` protects one record without magically replacing consistent design across multiple aggregates or external systems.

### 2.2. Optimistic vs. Pessimistic Locking

**Pessimistic locking** typically holds locks inside a short transaction—for example, `SELECT ... FOR UPDATE` on supporting databases—before deciding and writing. It fits high-contention situations or holding invariants in a short operation with matching DB features.

**Optimistic locking** fits when:

- Reads outnumber writes and conflicts are relatively rare.
- Users edit data in a UI over spans too long to hold a DB transaction.
- You want to detect stale edits without serializing all operations at the application layer.
- Clear conflict handling exists: notify the user or run bounded, valid retries.

Do not choose based on the slogan "optimistic is faster": under heavy contention, retries can raise load, latency, and complexity. Measure real workloads.

## 3. Version Is a Consistency Contract, Not Decoration

### 3.1. What Does a Version Represent?

In this example, `version` belongs to **a learner's study plan**, stored in the `study_plans` record. It is a non-negative integer incremented after each accepted change:

```text
v4 --Device A writes successfully--> v5 --Device B uses v4--> conflict
```

Important requirements:

- Version is generated/managed at the **authoritative data source**; never trust a new version sent by the client.
- On update, client/application provides **`expectedVersion`**: the version *observed*. Never send "new version will be 5" and expect the DB to trust it.
- The DB increments version in the same write: `version = version + 1`.
- Every write path to the same object must follow the convention. An admin script bypassing `version` can break the guarantee.
- Version must have sufficient range and validation; do not use floats, negative numbers, random strings, or low-resolution timestamps without equivalent guarantees.

Version may be an incrementing integer, opaque token, or equivalent mechanism. The example uses integers for readability. A `"last_updated_at"` timestamp is safe only if resolution, atomicity, clock/uniqueness, and comparisons are guaranteed; never assume timestamps always prevent lost updates.

### 3.2. Version Differs from Idempotency Key and Event Sequence

| Identifier | Purpose | Example |
| --- | --- | --- |
| **Entity/aggregate ID** | Identifies which object is edited | `plan-17` |
| **Expected version** | Identifies which snapshot is being edited | `4` |
| **New version** | Indicates state after commit | `5` |
| **Idempotency key** | Identifies a retried **intent/request** to prevent duplicate execution | `request-8f...` |
| **Event sequence** | Positions an event's order in a stream/log | `event #83` |
| **Correlation ID** | Traces calls across multiple services | `trace-abc` |

Never substitute version for an idempotency key: the same version can face **multiple different competing commands**, and the same command can be resent after a lost response. Version detects state conflicts; idempotency handles **request** repetition.

### 3.3. Conflict Does Not Mean "Invalid Data"

Suppose the user enters a target of **5 days/week**, valid per domain rules. Yet the record moved from v4 to v5 before this request arrived. The command is rejected **because it rests on stale data**, not because the number 5 is wrong.

Distinguish:

- `VALIDATION_FAILED`: data rules disallow the value.
- `VERSION_CONFLICT`: state at write time differs from the version the user knew.
- `NOT_FOUND`: object does not exist or is hidden by authorization policy.
- `UNAVAILABLE`: data source unreachable; unknown whether write succeeded.

Presenters/controllers must communicate differently so users know whether to **fix input**, **reload/merge**, **check permissions**, or **retry once the service recovers**.

## 4. Choosing Aggregate Boundaries and Protected Data

If `version` belongs to **one study plan**, edits to `weeklyTarget` and `note` contend on the same object. Every command modifying either field must use the same CAS rule to prevent lost updates.

Splitting `weeklyTarget` and `note` into two independent data sources/versions can reduce conflicts between unrelated edits. However, that is a **business modeling and access-pattern decision**, not a trick to apply by default. A multi-field edit must remain atomic if users expect it to be.

### 4.1. Single-Record Boundary vs. Multi-Object Boundary

- **Same aggregate:** one aggregate version can protect multiple fields/components of the aggregate if persistence ensures atomic updates.
- **Two aggregates:** separate CAS on each aggregate does not necessarily protect invariants summing both objects.
- **Multiple databases/APIs:** versioning in one database does not automatically create distributed transactions or exactly-once semantics.

For instance, a **total available seats limit on a course** must be checked at the authoritative source and commit point. Two independent enrollment records with their own versions **are insufficient** to guarantee total learners never exceed capacity without a coordination point.

### 4.2. Who Owns Version Information?

The use case needs to know `version` because it is part of the **consistency precondition**. The domain needs no SQL syntax. The persistence adapter knows the `version` column, conditional statements, and transactions. The HTTP adapter knows `If-Match` or the API's `expectedVersion` field, and must never silently ignore conflicts.

## 5. Designing Domain Models and Policies

We use the **Update Weekly Study Target** use case. Illustrative rules:

1. Learners edit only their own plans; identity comes from the authenticated principal.
2. Weekly target is an integer number of days between **1 and 7**.
3. Note length is at most **200 Unicode code points** after trimming. This is an illustrative rule; a product may choose byte or grapheme-cluster limits and must test that exact definition.
4. An accepted change increments `version` by exactly one, even if the new value equals the old value (per example contract).
5. If `version` changed, never silently overwrite newer data.

### 5.1. Domain Imports Neither SQL Nor HTTP

```ts
// study-plan/domain/study-plan.ts
export type StudyPlanSnapshot = Readonly<{
  planId: string;
  learnerId: string;
  weeklyTarget: number;
  note: string;
  version: number;
}>;

export type RevisedSettings = Readonly<{
  weeklyTarget: number;
  note: string;
}>;

export class InvalidStudyPlanSettingsError extends Error {
  constructor() {
    super("Invalid study plan settings");
  }
}

// Domain policy: how weekly target and note may be updated.
export function reviseStudyPlanSettings(
  weeklyTarget: number,
  note: string
): RevisedSettings {
  if (!Number.isInteger(weeklyTarget) ||
      weeklyTarget < 1 || weeklyTarget > 7) {
    throw new InvalidStudyPlanSettingsError();
  }
  if (typeof note !== "string") {
    throw new InvalidStudyPlanSettingsError();
  }

  const cleanedNote = note.trim();
  if (Array.from(cleanedNote).length > 200) {
    throw new InvalidStudyPlanSettingsError();
  }

  return { weeklyTarget, note: cleanedNote };
}
```

The policy determines only **which values are valid**. There is no `PrismaClient`, `HttpRequest`, `EntityManager`, or HTTP status code. The snapshot carries `version` because the use case needs the observed state, yet the domain function runs no queries or version comparisons.

A behavior-rich entity can encapsulate `reviseStudyPlanSettings` as a method if the plan has more invariants. This example uses a pure function to keep focus on transactions and optimistic locking; not every domain model has to be a class.

## 6. Application Port: Expressing Conditional Updates

The port is a contract **owned by the application layer**; the SQL adapter implements it. Never create an unconditional `save(plan)` when the use case requires lost-update detection.

```ts
// study-plan/application/ports/study-plan-store.ts
import { type StudyPlanSnapshot } from
  "../../domain/study-plan";

export type UpdateIfVersionInput = Readonly<{
  planId: string;
  learnerId: string;
  expectedVersion: number;
  weeklyTarget: number;
  note: string;
}>;

export type ConditionalUpdateReceipt =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>;

export interface StudyPlanStore {
  findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null>;

  updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt>;
}
```

**Commitments of `updateIfVersion`:**

- Update only the exact plan belonging to the specified learner.
- Write `weeklyTarget` and `note` **as one atomic update** when current version equals `expectedVersion`.
- On success, increment version by exactly one and return the committed version.
- When no record matches the precondition, return `VERSION_CONFLICT`; never overwrite.
- On database errors, **throw a normalized infrastructure error** or appropriate application error type; never return `VERSION_CONFLICT` for a timeout.

If the object was deleted between read and write, `UPDATE` affects 0 rows. This port chooses to return `VERSION_CONFLICT` so the caller **reloads** and discovers the new state, instead of guessing "deleted" from 0 rows. Another contract could classify after a fresh read, while noting race windows.

### 6.1. Why Keep `learnerId` in the Write Statement?

The interactor already checked ownership on read, yet changes can occur between read and write. Including `learner_id = ...` in the `UPDATE` predicate prevents updating the wrong object if ownership changes (depending on business rules). More importantly, no caller can bypass user boundaries simply by guessing a `planId`.

In production, authorization may also rely on row-level security, tenant IDs, or other policy checks; this is **defense in depth**, not a replacement for principal authentication and use-case authorization.

## 7. Use Case: Pre-Compare Version, Re-Verify at Write Time

Application exposes an input port for editing the plan. Each command carries `expectedVersion`—the version the user loaded—plus the desired values.

### 7.1. Behavioral Contract of the Input Port

```ts
// study-plan/application/change-study-plan.ts
export type ChangeStudyPlanCommand = Readonly<{
  planId: string;
  actorLearnerId: string; // provided by authenticated adapter
  expectedVersion: number;
  weeklyTarget: number;
  note: string;
}>;

export type ChangeStudyPlanResult =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>
  | Readonly<{ kind: "VALIDATION_FAILED" }>
  | Readonly<{ kind: "INVALID_COMMAND" }>;

export interface ChangeStudyPlan {
  execute(
    command: ChangeStudyPlanCommand
  ): Promise<ChangeStudyPlanResult>;
}
```

Results can be consumed by HTTP, CLI, or any other UI adapter. `VERSION_CONFLICT` is not synonymous with HTTP 409/412; it is an **application result code** leaving presentation to the interface layer.

### 7.2. Interactor Has No Dependency on SQL Adapters

```ts
// study-plan/application/change-study-plan-interactor.ts
import {
  type ChangeStudyPlan,
  type ChangeStudyPlanCommand,
  type ChangeStudyPlanResult
} from "./change-study-plan";
import {
  reviseStudyPlanSettings,
  InvalidStudyPlanSettingsError
} from "../domain/study-plan";
import {
  type StudyPlanStore
} from "./ports/study-plan-store";

export class ChangeStudyPlanInteractor implements ChangeStudyPlan {
  constructor(private readonly store: StudyPlanStore) {}

  async execute(
    command: ChangeStudyPlanCommand
  ): Promise<ChangeStudyPlanResult> {
    if (typeof command.planId !== "string" ||
        typeof command.actorLearnerId !== "string" ||
        !command.planId.trim() ||
        !command.actorLearnerId.trim() ||
        !Number.isSafeInteger(command.expectedVersion) ||
        command.expectedVersion < 0 ||
        typeof command.note !== "string" ||
        typeof command.weeklyTarget !== "number") {
      return { kind: "INVALID_COMMAND" };
    }

    const current = await this.store.findForLearner(
      command.planId,
      command.actorLearnerId
    );
    if (current === null) {
      // Do not reveal another user's plan.
      return { kind: "NOT_FOUND" };
    }

    // Fail fast on stale snapshot to avoid unnecessary work.
    // This is NOT yet the decisive write-time check.
    if (current.version !== command.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }

    let revised;
    try {
      revised = reviseStudyPlanSettings(
        command.weeklyTarget,
        command.note
      );
    } catch (error) {
      if (error instanceof InvalidStudyPlanSettingsError) {
        return { kind: "VALIDATION_FAILED" };
      }
      throw error;
    }

    // Re-check version atomically inside the adapter's UPDATE.
    const receipt = await this.store.updateIfVersion({
      planId: command.planId,
      learnerId: command.actorLearnerId,
      expectedVersion: command.expectedVersion,
      weeklyTarget: revised.weeklyTarget,
      note: revised.note
    });

    if (receipt.kind === "VERSION_CONFLICT") {
      return { kind: "VERSION_CONFLICT" };
    }
    return { kind: "UPDATED", newVersion: receipt.newVersion };
  }
}
```

**The critical part** is `updateIfVersion`. Two requests can both pass `current.version === expectedVersion`. Without CAS in the repository, both would overwrite. The application-level version check only enables **failing early** in some cases; **correctness lives in the atomic write operation**.

The use case chooses an order: verify record and version first, then validate content. Thus a command that is both stale and has an invalid `weeklyTarget` may receive `VERSION_CONFLICT` first. This is a tested behavioral choice; another product may prioritize validation, provided the behavior is specified consistently.

### 7.3. Why Not Automatically Bump `expectedVersion` and Retry?

User B submitted target 2 based on v4 data. Meanwhile A updated target to 5 in v5. If the interactor reads v5 and immediately writes 2 with `expectedVersion=5`, the system **no longer detects that user B acted on stale data**; it simply rubber-stamps an overwrite.

For **manual human edits**, always return conflict so the user sees the new data and decides how to apply theirs. Automatic retries are safe only when the command has clear semantics (e.g., "increment view count by one" within limits) that can be recomputed on the new snapshot without distorting intent.

## 8. Persistence Adapter: CAS Must Live in One Atomic Statement

A relational database can implement optimistic locking by putting `version` in the `WHERE` clause.

### 8.1. Illustrative Schema

```sql
-- Illustrative PostgreSQL; not an auto-run migration.
CREATE TABLE study_plans (
    plan_id       TEXT PRIMARY KEY,
    learner_id    TEXT NOT NULL,
    weekly_target INTEGER NOT NULL CHECK (weekly_target BETWEEN 1 AND 7),
    note          TEXT NOT NULL,
    version       INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE INDEX study_plans_owner_idx
    ON study_plans (learner_id);
```

The `INTEGER` limit serves the example. Long-lived or high-churn systems must design against integer overflow, using `BIGINT` / opaque tokens and matching mappers. In TypeScript, when PostgreSQL `BIGINT` returns strings, **never coerce arbitrary 64-bit values to `number`** without checking safe-integer bounds.

The database `CHECK` constraint is a data-protection layer; the domain still verifies policies. The SQL adapter does not decide allowed study targets on the domain's behalf.

### 8.2. Proper Atomic Write

```sql
UPDATE study_plans
SET
    weekly_target = $1,
    note = $2,
    version = version + 1
WHERE
    plan_id = $3
    AND learner_id = $4
    AND version = $5
RETURNING version;
```

Parameters are `weeklyTarget`, `note`, `planId`, `learnerId`, and **`expectedVersion`**. They must be bound using parameterized queries, never concatenating SQL strings from HTTP inputs.

When the statement returns one row, the update matched `version` and the new version is what the DB returned. When zero rows return, **no update occurred**; the adapter returns `VERSION_CONFLICT` per contract so the caller can re-read if needed to tell deletion from modification.

### 8.3. TypeScript PostgreSQL Adapter Example

```ts
// study-plan/adapters/persistence/postgres-study-plan-store.ts
import {
  type StudyPlanStore,
  type UpdateIfVersionInput,
  type ConditionalUpdateReceipt
} from "../../application/ports/study-plan-store";
import {
  type StudyPlanSnapshot
} from "../../domain/study-plan";

type PlanRow = Readonly<{
  plan_id: string;
  learner_id: string;
  weekly_target: number;
  note: string;
  version: number;
}>;

type VersionRow = Readonly<{ version: number }>;

// Internal driver contract of the adapter, NOT part of application.
interface SqlClient {
  query<T>(
    sql: string,
    values: readonly unknown[]
  ): Promise<Readonly<{ rows: readonly T[] }>>;
}

export class PostgresStudyPlanStore implements StudyPlanStore {
  constructor(private readonly db: SqlClient) {}

  async findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null> {
    const result = await this.db.query<PlanRow>(
      "SELECT plan_id, learner_id, weekly_target, note, version " +
      "FROM study_plans WHERE plan_id = $1 AND learner_id = $2",
      [planId, learnerId]
    );
    const row = result.rows[0];
    if (!row) return null;
    if (!Number.isSafeInteger(row.version) || row.version < 0) {
      throw new Error("Invalid version returned by storage");
    }
    return {
      planId: row.plan_id,
      learnerId: row.learner_id,
      weeklyTarget: row.weekly_target,
      note: row.note,
      version: row.version
    };
  }

  async updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt> {
    const result = await this.db.query<VersionRow>(
      "UPDATE study_plans " +
      "SET weekly_target = $1, note = $2, version = version + 1 " +
      "WHERE plan_id = $3 AND learner_id = $4 AND version = $5 " +
      "RETURNING version",
      [
        input.weeklyTarget, input.note,
        input.planId, input.learnerId, input.expectedVersion
      ]
    );

    const row = result.rows[0];
    if (!row) return { kind: "VERSION_CONFLICT" };
    if (!Number.isSafeInteger(row.version)) {
      throw new Error("Invalid updated version returned by storage");
    }
    return { kind: "UPDATED", newVersion: row.version };
  }
}
```

**Limitations of the snippet:** `SqlClient` represents an externally supplied SQL client. A real driver may return unvalidated runtime data, have specific `INTEGER`/`BIGINT` conversions, and throw distinct connection/transaction errors. Production adapters must verify schema and **normalize infrastructure errors** rather than leaking driver messages into HTTP responses.

If a database/ORM does not support `RETURNING`, use affected row counts or an equivalent CAS API, ensuring the predicate and write execute atomically. Never replace it with `SELECT version` followed by an unconditional `UPDATE`.

### 8.4. Wrong Approach: Check First Then Write

```ts
// COUNTEREXAMPLE: two requests can both pass the if check.
const plan = await db.findById(planId);
if (plan.version !== expectedVersion) {
  throw new Error("Conflict");
}
await db.updateWithoutVersionCondition(planId, newSettings);
```

Right after the `if`, another request can still write a new version. Without a write-time check, this suffers from a **time-of-check-to-time-of-use race**. The fix is a CAS statement, or a transaction with isolation/locks strong enough to guard the condition, tested under concurrent workloads.

### 8.5. Does a Single `UPDATE` Need an Explicit Transaction?

A single-table `UPDATE ... WHERE version = ... RETURNING` is typically already executed by the database as an atomic unit. However, if the use case must:

- Edit the plan,
- Write a change-history record,
- Write an event to the outbox table,

then **all three must share the same transaction** if the contract requires joint commit/rollback. CAS still runs inside that transaction; never write the outbox before knowing CAS succeeded.

## 9. Execution Path When Two Requests Share the Same Version

```mermaid
sequenceDiagram
    participant A as Device A
    participant B as Device B
    participant UC as Use case
    participant DB as SQL store
    A->>UC: Edit to 5, expected=4
    B->>UC: Edit to 2, expected=4
    UC->>DB: UPDATE ... WHERE version=4 (A)
    DB-->>UC: 1 row, newVersion=5
    UC-->>A: UPDATED, version=5
    UC->>DB: UPDATE ... WHERE version=4 (B)
    DB-->>UC: 0 rows
    UC-->>B: VERSION_CONFLICT
    B->>UC: GET latest plan
    UC->>DB: SELECT current
    DB-->>UC: weeklyTarget=5, version=5
    UC-->>B: Display latest and choices
```

The exact order of which request wins **is not guaranteed**. If B writes first, B succeeds and A conflicts. What is guaranteed is that **two writes with the same `expectedVersion` cannot both report success on a properly CAS-protected record**.

**Specifically:** the DB may lock rows or perform MVCC checks when executing the statement; the application must not assume concurrent operations run strictly in HTTP arrival order. Concurrency tests must assert **set outcomes** (one succeeds, one conflicts), not force request A to always win.

## 10. HTTP API: Using Version or `If-Match` to Pass Preconditions

An HTTP API can accept `expectedVersion` in a JSON body, or use **HTTP conditional requests** with `ETag` and `If-Match`. A common representation:

```http
GET /study-plans/plan-17

HTTP/1.1 200 OK
ETag: "plan-17-v4"
Content-Type: application/json

{"planId":"plan-17","weeklyTarget":3,"note":"Review Dependency Rule","version":4}
```

After the user edits:

```http
PATCH /study-plans/plan-17
If-Match: "plan-17-v4"
Content-Type: application/json

{"weeklyTarget":5,"note":"Study consistently 5 days"}
```

On successful update, the server can return `204 No Content` with `ETag: "plan-17-v5"`. If the version changed before write time, an `If-Match` API typically returns **412 Precondition Failed**. If the API requires a precondition and the client omits it, it can return **428 Precondition Required**. If not using HTTP conditional headers and passing version in the command body, **409 Conflict** is a common choice for state conflicts.

**Important regarding ETag:** `If-Match` uses **strong comparison**. Never use weak ETags such as `W/"plan-17-v4"` to guard writes. A strong ETag may be generated like the example only if it genuinely changes whenever the relevant representation changes; if `GET` responses also vary by locale or non-versioned data, design an appropriate validator. Putting quotes around a version string does not by itself satisfy HTTP strong-validator semantics.

### 10.1. Controller Must Not Trust Another Resource's ETag

When decoding `If-Match`, verify the token belongs to **the exact target object**, matches the format, and has a safe integer version. Never accept `plan-99`'s token and use its version to edit `plan-17`.

```ts
// study-plan/adapters/http/study-plan-controller.ts
import {
  type ChangeStudyPlan
} from "../../application/change-study-plan";

type HttpPatchRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  planIdParam: unknown;
  ifMatch: unknown;
  body: unknown;
}>;

type HttpReply = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body?: unknown;
}>;

function etag(planId: string, version: number): string {
  return '"' + planId + '-v' + version + '"';
}

function parseVersionFromIfMatch(
  value: unknown,
  planId: string
): number | null {
  if (typeof value !== "string") return null;
  const prefix = '"' + planId + '-v';
  if (!value.startsWith(prefix) || !value.endsWith('"')) {
    return null;
  }
  const digits = value.slice(prefix.length, -1);
  if (!/^(0|[1-9][0-9]*)$/.test(digits)) return null;
  const version = Number(digits);
  return Number.isSafeInteger(version) ? version : null;
}

function parsePatchBody(value: unknown):
  Readonly<{ weeklyTarget: number; note: string }> | null {
  if (typeof value !== "object" ||
      value === null || Array.isArray(value)) {
    return null;
  }
  const fields = value as Record<string, unknown>;
  if (typeof fields.weeklyTarget !== "number" ||
      typeof fields.note !== "string") {
    return null;
  }
  return {
    weeklyTarget: fields.weeklyTarget,
    note: fields.note
  };
}

export class StudyPlanController {
  constructor(private readonly useCase: ChangeStudyPlan) {}

  async patch(request: HttpPatchRequest): Promise<HttpReply> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    const planId = request.planIdParam;
    if (typeof planId !== "string" ||
        !/^[A-Za-z0-9_-]{1,64}$/.test(planId)) {
      return { statusCode: 400, body: { error: "invalid_plan_id" } };
    }
    if (request.ifMatch === undefined) {
      return { statusCode: 428, body: { error: "version_required" } };
    }
    const expectedVersion = parseVersionFromIfMatch(
      request.ifMatch, planId
    );
    if (expectedVersion === null) {
      return { statusCode: 400, body: { error: "invalid_if_match" } };
    }
    const input = parsePatchBody(request.body);
    if (input === null) {
      return { statusCode: 400, body: { error: "invalid_body" } };
    }

    const result = await this.useCase.execute({
      planId,
      actorLearnerId: request.principal.learnerId,
      expectedVersion,
      weeklyTarget: input.weeklyTarget,
      note: input.note
    });

    switch (result.kind) {
      case "UPDATED":
        return {
          statusCode: 204,
          headers: { ETag: etag(planId, result.newVersion) }
        };
      case "VERSION_CONFLICT":
        return { statusCode: 412, body: { error: "version_conflict" } };
      case "NOT_FOUND":
        return { statusCode: 404, body: { error: "plan_not_found" } };
      case "VALIDATION_FAILED":
        return { statusCode: 422, body: { error: "invalid_study_plan" } };
      case "INVALID_COMMAND":
        return { statusCode: 400, body: { error: "invalid_command" } };
    }
  }
}
```

This controller illustrates the mapping path, not a full HTTP framework implementation. A real adapter must validate authentication middleware, `Content-Type`, body size, duplicate/multi-value headers, and ensure `GET` uses **the same validator rules**; never accept `principal` directly from client JSON. When returning 204, **send no response body**.

### 10.2. What Should Conflict Responses Let Users Do?

Instead of a generic "Error occurred, please try again," the UI can say:

> "The plan was updated on another device. Please review the latest version before saving your changes."

The HTTP channel can return 412 with `version_conflict`. The client fetches the latest `GET`, compares the two versions, and lets the user choose which changes to keep. Never force users to guess which data was lost.

If you want to include the new snapshot directly inside the conflict response, re-verify permissions and remember the snapshot can still change between query and response. Returning a simple conflict code and having the client re-`GET` is usually easier to get right.

## 11. Unit Testing the Use Case: Protecting the Version Contract Without a Database

We test application using a fake `StudyPlanStore`. The fake lets us control the read snapshot, count write attempts, and simulate a conflict occurring **after the use case read a valid version**.

### 11.1. Version-Conditional Fake Store

```ts
// study-plan/application/change-study-plan-interactor.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { ChangeStudyPlanInteractor } from
  "./change-study-plan-interactor";
import {
  type StudyPlanStore,
  type UpdateIfVersionInput,
  type ConditionalUpdateReceipt
} from "./ports/study-plan-store";
import { type StudyPlanSnapshot } from
  "../domain/study-plan";

class FakeStudyPlanStore implements StudyPlanStore {
  current: StudyPlanSnapshot | null = {
    planId: "plan-17",
    learnerId: "learner-7",
    weeklyTarget: 3,
    note: "Old version",
    version: 4
  };

  writes = 0;
  conflictAtWrite = false;

  async findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null> {
    const current = this.current;
    if (!current ||
        current.planId !== planId ||
        current.learnerId !== learnerId) {
      return null;
    }
    return { ...current };
  }

  async updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt> {
    this.writes++;
    const current = this.current;
    if (this.conflictAtWrite || !current ||
        current.planId !== input.planId ||
        current.learnerId !== input.learnerId ||
        current.version !== input.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }
    this.current = {
      ...current,
      weeklyTarget: input.weeklyTarget,
      note: input.note,
      version: current.version + 1
    };
    return {
      kind: "UPDATED",
      newVersion: this.current.version
    };
  }
}

const command = {
  planId: "plan-17",
  actorLearnerId: "learner-7",
  expectedVersion: 4,
  weeklyTarget: 5,
  note: "Study 5 days"
} as const;
```

The fake implements in-memory CAS logic to support unit tests, **not proving real DB atomicity**. The `conflictAtWrite` flag lets us inject a post-read conflict to verify the interactor does not ignore the port's outcome.

### 11.2. Successful Update with Matching Version

```ts
test("matching version persists values and returns new version", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "UPDATED", newVersion: 5 });
  assert.equal(store.writes, 1);
  assert.equal(store.current?.weeklyTarget, 5);
  assert.equal(store.current?.note, "Study 5 days");
  assert.equal(store.current?.version, 5);
});
```

This test protects the semantics callers expect: without concurrent changes, exactly one update is committed and version increments.

### 11.3. Stale Snapshot Must Be Rejected Before Writing

```ts
test("stale expectedVersion does not invoke write operation", async () => {
  const store = new FakeStudyPlanStore();
  store.current = { ...store.current!, version: 5 };

  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "VERSION_CONFLICT" });
  assert.equal(store.writes, 0);
  assert.equal(store.current.weeklyTarget, 3);
});
```

This checks the **early-detection path**. However, with only this test, one might accidentally implement `UPDATE` without `WHERE version` and still see green tests. You must also test post-read conflicts.

### 11.4. Changes Happening After Read Must Still Not Report Success

```ts
test("when CAS reports conflict after read, interactor returns conflict", async () => {
  const store = new FakeStudyPlanStore();
  store.conflictAtWrite = true;
  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "VERSION_CONFLICT" });
  assert.equal(store.writes, 1);
  assert.equal(store.current?.weeklyTarget, 3);
  assert.equal(store.current?.version, 4);
});
```

This confirms application **trusts the write-time check result**, not just the snapshot it read.

### 11.5. Invalid Rules and Unauthorized Access Have Distinct Results

```ts
test("target outside 1-7 is not written", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({ ...command, weeklyTarget: 9 });

  assert.deepEqual(result, { kind: "VALIDATION_FAILED" });
  assert.equal(store.writes, 0);
});

test("another user cannot find or edit this plan", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({
      ...command,
      actorLearnerId: "another-learner"
    });

  assert.deepEqual(result, { kind: "NOT_FOUND" });
  assert.equal(store.writes, 0);
});

test("negative expectedVersion is rejected before write access", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({ ...command, expectedVersion: -1 });

  assert.deepEqual(result, { kind: "INVALID_COMMAND" });
  assert.equal(store.writes, 0);
});
```

These tests do not start an HTTP server, SQL driver, or real transaction. They test **use-case orchestration and outcome classification**, not database concurrency.

## 12. Integration Tests: Proving CAS Is Truly Atomic

### 12.1. Why Are Tests Against a Real Database Needed?

A JavaScript fake executes updates sequentially and exposes no DB lock/MVCC history. A SQL adapter could be implemented wrongly:

```sql
-- COUNTEREXAMPLE: version read earlier is not checked at write time.
UPDATE study_plans
SET weekly_target = $1, version = version + 1
WHERE plan_id = $2;
```

Use case unit tests might not catch the missing `AND version = $3`. Integration tests must use the actual SQL adapter, database, and deployed transaction isolation.

### 12.2. Contention Test Scenario

**Arrange:**

1. Create `plan-17` belonging to `learner-7`, version 4, target 3.
2. Prepare **two separate connections** or two transactions able to run concurrently.
3. Both requests use `expectedVersion = 4`; one wants 5 days, the other wants 2 days.
4. Use a barrier/test synchronization if needed so both are ready to write, independent of machine timing.

**Act:** execute both `updateIfVersion` calls nearly concurrently.

**Assert:**

- **Exactly one** `UPDATED` result.
- **Exactly one** `VERSION_CONFLICT` result (per the example's adapter contract and retry config).
- Database has version 5, not 6.
- Final value is 5 **or** 2, matching the winning request.
- No intermediate/overwritten state after both return.

```ts
// Pseudo integration test — dbFixture and realStore are project
// test harnesses, not built-in Node.js functions.
test("two CAS writes with same version commit only once", async () => {
  await dbFixture.resetPlan({
    planId: "plan-17",
    learnerId: "learner-7",
    weeklyTarget: 3,
    note: "Old version",
    version: 4
  });

  const payload = {
    planId: "plan-17",
    learnerId: "learner-7",
    expectedVersion: 4,
    note: "Concurrent"
  };
  const [a, b] = await Promise.all([
    realStoreA.updateIfVersion({ ...payload, weeklyTarget: 5 }),
    realStoreB.updateIfVersion({ ...payload, weeklyTarget: 2 })
  ]);

  const kinds = [a.kind, b.kind].sort();
  assert.deepEqual(kinds, ["UPDATED", "VERSION_CONFLICT"]);

  const latest = await dbFixture.readPlan("plan-17");
  assert.equal(latest.version, 5);
  assert.ok([2, 5].includes(latest.weeklyTarget));
});
```

This test **illustrates structure**, not a runnable test as-is since it needs DB fixtures, two repositories/connections, and real concurrency. Tests should also repeat across fresh rows and cover rollbacks, network errors, and post-conflict application flows. Never assume request A always wins.

### 12.3. Other Races to Test

| Scenario | What to Confirm |
| --- | --- |
| Two updates with same expected version | One succeeds, one conflicts; no lost update |
| Concurrent update and delete | Does not mistakenly modify deleted record; classifies per contract |
| Update near version overflow | Does not silently wrap back to an old number |
| SQL timeout during commit | Does not assume absolute failure; reconciliation path exists |
| Editing note while keeping old target | Version still increments if contract counts every accepted edit |
| Updating multiple fields at once | Never commits one field while another fails |
| Admin scripts or background jobs | Other write paths also preserve/increment version |
| Data read from lagging replica | Stale snapshot never becomes the final write authority |

Run these tests in a DB environment matching the actual engine, version, and isolation of production. In-memory SQLite, mock ORMs, or fake libraries are not equivalent to production PostgreSQL/MySQL/SQL Server concurrency.

## 13. Handling Conflicts: Return to User, Merge, or Retry?

No single retry strategy fits every use case. Handling depends on **the meaning of the operation**.

### 13.1. For Intentional Human Edits, Prefer Surfacing Conflicts

Device A raised target from 3 to 5. Device B, looking at v4, picked 2 because of an upcoming business trip. If B conflicts and automatically reads v5 to reapply 2, A's latest choice is lost without anyone being notified.

Safe flow:

1. Server returns `VERSION_CONFLICT` / HTTP 412.
2. UI preserves user B's entered content; **do not clear the form**.
3. UI fetches the latest snapshot and shows the v4 vs. v5 diff.
4. User B decides whether to keep target 5, change to 2 on the new version, or combine independent fields.
5. If saving again, send a **new request with `expectedVersion = 5`** after reviewing the changes.

This is a **fresh user decision**, not a silent retry of the old request.

### 13.2. When Is Auto-Merging Possible?

Two users edit **two different fields**: A edits the note, B edits the day count. If the product has a field-level patch contract and knows fields are independent, merging can be designed:

- Fetch original v4, current v5, and B's changes.
- Compute field-level diffs and check whether both touched the same field.
- If semantically non-conflicting, apply B's change onto v5 via a **new CAS**.
- If A and B edited the same field or a cross-field invariant applies, prompt the user to resolve.

**Never infer safety merely from "two different fields."** Two fields may depend on each other in business rules; for instance, start time and end time must preserve ordering. When cross-field invariants exist, the domain must revalidate the merged result.

### 13.3. When Is Automatic Retry Reasonable?

A command whose semantics are **independent of the old snapshot** can retry after reloading, for example:

- "Mark lesson X completed," with idempotency constraints and valid progress recording.
- "Increment counter by one," if each request has a unique ID to avoid double-counting after timeouts.
- "Add a missing tag," if set structure and invariants permit.

Retry patterns must be bounded:

```text
for attempt in 1..MAX_ATTEMPTS:
    snapshot = read_latest()
    decision = domain_decide(snapshot, original_intent)
    if decision is business_rejection:
        return rejection
    receipt = CAS(snapshot.version, decision.new_state)
    if receipt is UPDATED:
        return success
    if receipt is VERSION_CONFLICT:
        continue (bounded, optionally backoff)
return conflict_or_busy
```

This is **pseudocode**; do not apply it mechanically to payment transactions or non-idempotent operations. After every conflict, **reload and re-evaluate domain invariants**, never merely swap in the new version and replay stale state. Bound attempts, avoid retry storms, and emit conflict metrics.

### 13.4. Distinguishing Version Retries from Infrastructure Failure Retries

| Situation | Is Commit Outcome Known? | Approach |
| --- | --- | --- |
| CAS returns 0 rows per contract | Known that update did **not** apply | Return conflict or bounded retry after reload |
| Confirmed transaction rollback | Known changes in transaction did not commit | May retry if operation is safe per contract |
| Database timeout before sending command | Command unexecuted, pending verification | Appropriate connection retry policy |
| Lost response after sending `COMMIT` | May have committed | Never blindly resend side effects; reconcile/idempotency |
| Serialization/deadlock rejected by DB | Transaction typically rolled back per error semantics | Retry **entire transaction** if safe and controlled |

Never turn network errors into `VERSION_CONFLICT` to "simplify" the API. The two errors require different recovery strategies.

### 13.5. Backoff and Fairness

When many requests edit a hot record, immediate retries from everyone worsen contention. A reasonable strategy uses:

- Low max attempts, e.g., 2–3 for an appropriate workflow.
- Backoff and jitter to reduce thundering herds.
- Restricting retries on calls with non-compensatable side effects.
- Conflict and wait-time metrics to spot overly hot aggregate designs.

Numbers are only examples. Pick values based on SLOs, latency, conflict frequency, and business semantics rather than hardcoding one retry policy for every use case.

## 14. Multi-Step Transactions: Version, History, and Outbox Must Commit Together

Returning to the edit-study-plan use case. The product adds requirements:

1. Update target and note.
2. Store a change-history log with before/after versions.
3. Write a `StudyPlanChanged` event to the outbox so the reminder system sends notifications later.

If all three run separately:

```text
UPDATE plan (commit)
INSERT audit log (fail)
INSERT outbox (never runs)
```

then the plan changed without history or the event to emit. If the contract requires all three together, use a **single transaction at the same store**.

### 14.1. Transactions Must Not Lose CAS

```sql
BEGIN;

-- If 0 rows updated, ROLLBACK;
-- check row count in application/transaction runner.
UPDATE study_plans
SET weekly_target = $1,
    note = $2,
    version = version + 1
WHERE plan_id = $3
  AND learner_id = $4
  AND version = $5
RETURNING version;

-- ONLY execute the next two statements if UPDATE returned one row.
INSERT INTO study_plan_change_history
  (plan_id, from_version, to_version, weekly_target, note)
VALUES ($3, $5, $6, $1, $2);

INSERT INTO outbox_events
  (event_id, aggregate_id, aggregate_version, event_type, payload_json)
VALUES ($7, $3, $6, 'StudyPlanChanged', $8);

COMMIT;
```

This **illustrates SQL orchestration**, not an as-is runnable script: `$6` is the actual version from `RETURNING`, `$7` is an event ID generated by convention, `$8` is serialized JSON; history/outbox tables must be created separately. Code must **branch and roll back if `UPDATE` returns 0 rows**, and return `UPDATED` **only after `COMMIT` succeeds**.

An adapter transaction API can be organized as:

```ts
// Technical pseudocode inside persistence adapter.
async function savePlanAndOutbox(
  db: TransactionalSqlClient,
  input: UpdateIfVersionInput
): Promise<ConditionalUpdateReceipt> {
  return db.transaction(async (tx) => {
    const updated = await tx.casUpdateStudyPlan(input);
    if (updated === null) {
      // No state change; transaction helper finishes
      // without writing history/outbox.
      return { kind: "VERSION_CONFLICT" } as const;
    }

    await tx.insertChangeHistory({
      planId: input.planId,
      fromVersion: input.expectedVersion,
      toVersion: updated.newVersion,
      weeklyTarget: input.weeklyTarget,
      note: input.note
    });

    await tx.insertOutbox({
      eventId: newEventId(),
      aggregateId: input.planId,
      aggregateVersion: updated.newVersion,
      eventType: "StudyPlanChanged"
    });

    return { kind: "UPDATED", newVersion: updated.newVersion } as const;
  });
}
```

Names like `TransactionalSqlClient`, `casUpdateStudyPlan`, and `newEventId` are **adapter-internal pseudocode APIs**, not standard libraries. The transaction runner must confirm commit success before returning the result. If the callback finishes yet `COMMIT` fails or the response is lost, `UPDATED` cannot be claimed.

### 14.2. What Does a Transactional Outbox Solve?

An outbox guarantees **business state and the event-emission intent record** are saved in the same database transaction. An independent worker/publisher sends the event to the broker after commit.

What it does **not** guarantee:

- Does not create an atomic transaction between DB and broker.
- Does not guarantee the broker/consumer processes each event once.
- Does not replace consumer dedup/idempotency mechanisms.

A publisher may send successfully and lose the response, causing redelivery of the same event. Consumers must track processed event IDs or apply idempotent operations.

### 14.3. Never Hold a Transaction While Calling Slow Services

Never hold a DB transaction open to call email, SMS, or payment APIs with unknown latency. Doing so extends locks, raises conflicts, and creates situations requiring data rollback after an external system already produced side effects.

For post-commit side effects, use an outbox/workflow with state and reconciliation. Across multiple coordinating systems, consider sagas or process managers as needed; single-table optimistic versioning does not solve distributed consistency.

## 15. Limits: Single-Record Optimistic Locking Does Not Prevent Every Anomaly

### 15.1. Write Skew Across Two Independent Records

A course has two coordinators A and B. Policy requires **at least one active coordinator at all times**.

Two admins both see A=active, B=active. Admin X disables A; Admin Y disables B. If each only runs CAS on **the individual coordinator record**, both succeed because A's version never touches B's version. Final outcome: zero active coordinators.

```mermaid
sequenceDiagram
    participant X as Admin X
    participant Y as Admin Y
    participant DB as Database
    X->>DB: Read A=active, B=active
    Y->>DB: Read A=active, B=active
    X->>DB: CAS disable A, WHERE version_A=1
    DB-->>X: Succeeded
    Y->>DB: CAS disable B, WHERE version_B=1
    DB-->>Y: Succeeded
    Note over DB: 0 active coordinators remain!
```

This is **write skew**: two transactions modify two different rows based on a shared condition. Per-row CAS is insufficient to uphold the cross-row invariant.

Design directions:

1. **Move the invariant into a shared aggregate/coordination point** with its own version (e.g., a roster version for the coordinator group), and run CAS there.
2. Use appropriate **transaction isolation/locking** when reading and updating rows participating in the invariant.
3. Where supported and well designed, use **serializable isolation** and retry the entire transaction after serialization errors. Serializable protects outcomes equivalent to some serial order of transactions; read/write design and serialization error handling must still be right.
4. Use specialized constraints/triggers if the invariant can be expressed in the database and is tested.

No single solution should be applied out of habit to every problem. Aggregate and transaction boundaries must follow the **invariants to uphold**, not merely entity diagrams.

### 15.2. Seat Allocation Is a High-Contention Invariant

Suppose a course has one seat left and two learners register concurrently. If each request merely inserts a new enrollment record with its own version, both operations can succeed and exceed capacity.

A proper design typically needs an **authoritative counter/capacity**, checked and incremented atomically:

```sql
UPDATE course_offerings
SET enrolled_count = enrolled_count + 1,
    version = version + 1
WHERE offering_id = $1
  AND version = $2
  AND enrolled_count < capacity
RETURNING enrolled_count, version;
```

Then, in the **same transaction**, create the enrollment and outbox records. If inserting the enrollment fails or a unique constraint catches that the same learner already enrolled, **roll back the count increment as well**; never "lose a seat" because of a duplicate request.

Zero updated rows can mean:

- Version changed.
- Course is full.
- Course was deleted.

Never map all three to `COURSE_FULL` without evidence. You can reload per workflow to classify; reloading can also encounter concurrent changes, so final outcomes must be described carefully.

### 15.3. Phantoms and Predicate-Based Invariants

When a rule says "no active request exists" or "at most N records satisfy a condition," running CAS on existing records does not prevent another transaction from **inserting a new record** matching the condition. This class of issues relates to phantom/predicate anomalies.

Solutions can be unique/partial unique indexes, serializable isolation, or a versioned coordination point. For instance, "each learner has at most one active enrollment per course" typically needs a matching **unique constraint**, not merely a `SELECT ... WHERE active = true` check followed by `INSERT`.

### 15.4. Changes in Other Systems Are Outside This Transaction

If paid access is verified via a subscription API, the study-plan database cannot directly CAS the billing service's version. The system must accept consistency lag, define an authoritative checkpoint, or use compensating workflows when policy demands it.

The **Dependency Rule** still holds: the use case knows needed output ports without importing drivers or API SDKs. Proper layering alone does not automatically solve cross-service consistency.

## 16. Idempotency and Optimistic Locking Are Two Distinct Layers of Protection

### 16.1. Lost Response After Commit

Consider:

1. Client sends an update from v4 to v5.
2. Database commits successfully.
3. HTTP response is lost on the network.
4. Client thinks the request failed and resends with **the same `expectedVersion = 4`**.
5. The second CAS returns `VERSION_CONFLICT` because the DB is now at v5.

From a concurrency standpoint, the system is right: the second request rested on a stale version. Yet **the client still does not know whether its original request succeeded or someone else edited the data**. If an operation also charges money, emits events, or creates resources, uncontrolled retries can trigger duplicate side effects.

### 16.2. Idempotency Keys for Commands Needing Deduplication

A contract may require the client to send a unique `requestId` / `Idempotency-Key` for the same **intent**:

```text
requestId = request-8f2
planId = plan-17
expectedVersion = 4
weeklyTarget = 5
note = "Study 5 days"
```

The system saves a **receipt** tied to the request ID, caller scope, and command fingerprint (without exposing sensitive data), using an appropriate unique constraint and transaction:

- First time: execute CAS and store a receipt of the committed result.
- Resent with same key and **same payload**: return the stored receipt without reapplying side effects.
- Resent with same key and different payload: report key misuse / request conflict rather than pretending it is the same intent.
- If the original request is still in flight: return an in-progress status or coordinate so only one worker executes it.

Idempotency design must consider key retention, tenant/user scoping, crash recovery retries, and unknown commit errors. **Never cache keys only in one process's memory** if the app runs multiple instances or needs recovery across restarts.

### 16.3. How Do CAS and Idempotency Cooperate?

| Problem | Optimistic Version | Idempotency |
| --- | --- | --- |
| Two users edit v4 to two different values | Detects one request is no longer valid | Does not resolve conflict between two distinct intents |
| One user resends same request after lost response | May return conflict even though original request committed | Can retrieve receipt for that exact request |
| Two requests register the same learner/course | Prevents aggregate races if designed right | Prevents resending same request; unique constraint still required |
| Consumer reprocesses same event | Version can help check update order | Dedup by event ID or idempotent operations |

**Do not mistake** HTTP 412 for proof that "the original request did nothing." It only indicates the current request's version precondition no longer matches (per endpoint semantics).

## 17. Error Classification and System Observability

A sound concurrency-handling system must return meaningful statuses while recording operational signals for diagnosis.

### 17.1. Classification Table

| Event | Expected Application Result | Example HTTP Mapping | Approach |
| --- | --- | --- | --- |
| CAS update succeeds | `UPDATED` + `newVersion` | 200/204 + `ETag` | Continue with new snapshot |
| Version mismatch | `VERSION_CONFLICT` | 409 or 412 | Reload; user decides or controlled retry |
| Missing precondition per API contract | Protocol error | 428 | Require client to send `If-Match`/version |
| Malformed ID / numbers | `INVALID_COMMAND` / validation | 400/422 | Fix input |
| Not found or hidden by authz | `NOT_FOUND` | 404 | Return to list / check permissions |
| DB timeout or network failure | Infrastructure error / unavailable | 503/500 per contract | Track commit status, safe retry when allowed |
| SQL deadlock / serialization failure | Transaction rejected/rolled back (driver-dependent) | 503 or bounded internal retry | Controlled full-transaction retry |
| Enrollment unique constraint | Invariant-dependent: duplicate or write error | 409/200 when valid receipt exists | Reconcile by business key |

**Never** convert arbitrary SQL unique violations into `ALREADY_ENROLLED`. A database has many unique indexes; the error may stem from a colliding random ID, another constraint, or bad data. The adapter maps expected duplicates only when identifying the exact constraint and retrieving an authoritative receipt/record.

### 17.2. Useful Metrics

- CAS success rate and `VERSION_CONFLICT` rate by use case / aggregate type.
- Average retry count, retry distribution, and retry-budget exhaustion count.
- Write latency and contention rates on "hot" records.
- Timeout, deadlock, and serialization failures separated from business errors.
- Idempotency replay rate and conflicts from key reuse with mismatched payloads.
- Outbox backlog and redelivered event count; time from commit to consumer processing.

Never log raw learner `note` text, access tokens, payment details, or unnecessary PII in metrics. Metrics should focus on operation types, general causes, and controlled correlation IDs.

### 17.3. Why Not Retry Infinitely?

If conflicts happen continuously because many actors modify one object, unbounded retries only load the database further. Systems need caps, backoff where suitable, clear error codes, and ways for users/schedulers to try later. When contention is the norm, consider a dedicated atomic write point, aggregate partitioning, or a different locking strategy.

## 18. Exercise: Enrolling in a Class with One Seat Left

An online class has **capacity 50 learners**, with **49** currently enrolled. Two learners A and B send registration requests concurrently. Meanwhile, another device of A's may resend the identical request because it received no response.

Business constraints:

1. Enrolled learner count must never exceed capacity.
2. Each learner has at most one active enrollment for that class.
3. When eligible and seats exist, the system creates the enrollment, increments the counter, and writes the outbox event **in one transaction**.
4. A request rejected due to a version conflict may reload, re-evaluate capacity, and retry within reasonable bounds.
5. If already enrolled, resending must not claim an extra seat.
6. Never report "Enrolled successfully" merely because an event was enqueued if the enrollment transaction has not committed.
7. When the database loses response at commit, the system must not conclude the transaction did not occur.

### 18.1. Tasks

1. Identify which **aggregate / coordination point** needs a version to protect capacity.
2. Design an outbound port for version-conditional, duplicate-free enrollment.
3. Write the SQL CAS with `enrolled_count < capacity`, `version = expectedVersion`.
4. Explain handling when SQL CAS returns 0 rows: what are the possible causes?
5. Explain the transaction covering counter update, enrollment insert, and outbox insert.
6. Write concurrency tests for two learners competing for the last seat, the same learner sending two requests, and an enrollment insert failure after incrementing the counter.
7. Specify when to return `FULL`, `ALREADY_ENROLLED`, `CONFLICT`, and `UNAVAILABLE`.
8. Explain how idempotency keys and unique constraints play different roles.

### 18.2. Solution Outline: Use Case and Repository Contract

An example application contract could be:

```ts
// enrollment/application/ports/seat-allocation.ts
export type SeatAllocationCommand = Readonly<{
  offeringId: string;
  learnerId: string;
  expectedVersion: number;
  requestId: string;
}>;

export type SeatAllocationReceipt =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
      newVersion: number;
    }>
  | Readonly<{
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>;

export interface SeatAllocator {
  reserveOnce(
    command: SeatAllocationCommand
  ): Promise<SeatAllocationReceipt>;
}
```

This is a **simple port for the write portion**. The use case also needs output ports to read class state, check existing learner registrations, and verify eligibility policies. Thus `SeatAllocator` should not be treated as the entire use case.

**Important:** a port having only the three outcomes above does not mean it decides capacity exhaustion alone. The use case must **reload authoritative state** after conflict so the domain decides `FULL` when capacity is genuinely exhausted. If an atomic storage operation must classify `FULL` itself, the contract and locking/transaction levels must be designed explicitly rather than guessing from 0 updated rows.

### 18.3. Solution Outline: Transaction Inside the SQL Adapter

```sql
BEGIN;

-- 1. Check existing record for learner/offering per design.
--    Do not rely solely on SELECT here against concurrent requests.

-- 2. Execute CAS on the capacity coordination point.
UPDATE course_offerings
SET enrolled_count = enrolled_count + 1,
    version = version + 1
WHERE offering_id = $1
  AND version = $2
  AND enrolled_count < capacity
RETURNING version;

-- 3. Only if UPDATE returns one row, create the enrollment.
--    Requires UNIQUE constraint matching the business invariant.
INSERT INTO enrollments
  (enrollment_id, offering_id, learner_id)
VALUES ($3, $1, $4);

-- 4. Only if INSERT succeeds, write outbox.
INSERT INTO outbox_events
  (event_id, aggregate_id, event_type, payload_json)
VALUES ($5, $1, 'LearnerEnrolled', $6);

COMMIT;
```

This is **step-by-step illustrative SQL**, not run straight through unconditionally: branch/rollback if CAS returns 0 rows; if enrollment insert violates the unique constraint, **roll back the `enrolled_count` increment too**; never write outbox before enrollment creation succeeds.

A schema might use:

```sql
CREATE UNIQUE INDEX enrollment_once_per_offering
  ON enrollments (offering_id, learner_id);
```

This index fits the **assumption that one learner enrolls once per offering**. If the product allows cancelling and re-enrolling, design statuses/partial unique constraints or a different model per actual business invariants; never apply the index mechanically.

**When insert hits a unique conflict:** the transaction must roll back so no seat is consumed. Application can reload to return `ALREADY_ENROLLED` with the real ID, or report conflict and guide reconciliation. Never translate *every* unique error into learner duplicate without identifying the exact constraint.

### 18.4. Solution Outline: Distinguishing Three Causes of 0 CAS Rows

After the `UPDATE` matches nothing, a fresh authoritative read may reveal:

- Offering still exists yet `version` changed: this is a **version conflict**; bounded retry may be considered if appropriate.
- Offering exists and is at capacity: this is the **business condition `FULL`**; do not keep forcing writes.
- Offering does not exist or is no longer open: return `NOT_FOUND`/`CLOSED` per policy.

If concurrently an enrollment for that exact learner committed, return `ALREADY_ENROLLED` per business definition rather than `FULL` simply because the class is now full.

Because state can keep changing between reload and response, **final outcomes must rest on a consistent, testable workflow**, not merely issuing one extra `SELECT` and assuming the info stays immutable forever.

### 18.5. Suggested Test Matrix

| Test | Setup | Outcome to Verify |
| --- | --- | --- |
| Two learners contend for last seat | Capacity 50, count 49, two parallel requests | Only one new enrollment; final count 50, not 51 |
| Same learner sends two requests | Same offering, two parallel requests | Single enrollment; never consumes two seats |
| Version conflict while seats remain | One request bumps version, class not full | Can recompute and do bounded retry without stale state |
| Conflict and class now full | Other request took last seat | Returns `FULL` per authoritative state |
| Enrollment insert fails after CAS increments count | Inject SQL error before commit | Counter rolls back to prior value; no fake outbox |
| Outbox insert fails | Inject error before commit | No dangling enrollment or incremented counter |
| Lost response after commit | Fixed request ID, resend same payload | Proper reconciliation/receipt; no second enrollment |
| Same idempotency key with different payload | Change learner/offering under old key | Reject key reuse; do not treat as replay |

**Evaluation criteria:** do not prove only that the CAS SQL line works; prove the **overall invariants**: capacity, uniqueness, transaction/outbox, and retry behavior.

## 19. Misconceptions During Design Reviews

| Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Already checked version in the use case so it's safe." | Race window exists between read and write | Atomic conditional write at storage |
| "Two requests both read v4 so the first-arriving one always wins." | HTTP arrival order does not dictate commit order | Test one success/one conflict; don't force winner |
| "Using a transaction eliminates lost updates." | Read–modify–write from stale client can lack version precondition | Combine with CAS / proper isolation |
| "Per-row versioning prevents all write skew." | Invariants may span multiple rows | Guard coordination point/invariant, serializable, or constraints |
| "0 updated rows means out of seats." | Could also be stale version or deleted record | Classify per contract and reload appropriately |
| "If it timed out, it didn't write." | DB may have committed while response was lost | Idempotency / reconciliation |
| "Retrying just means swapping `expectedVersion`." | Can overwrite another user's intent | Reload, apply domain policy on original intent; don't auto-retry manual edits |
| "Version and idempotency key are the same." | One identifies a snapshot, the other a request | Protect both according to purpose |
| "Catch any SQL error and return `VERSION_CONFLICT`." | Network/schema errors are not contention | Normalize errors properly, telemetry |
| "Just send email inside the transaction on every write." | External side effects don't roll back, long transactions | Write outbox in tx; publish after commit |
| "Seeing ETag means `If-Match` is automatically safe." | ETag must bind to exact resource/representation with strong comparison | Design proper validators, test HTTP conditional requests |
| "CAS on individual enrollment protects shared capacity." | Two distinct enrollment rows don't contend | CAS shared counter / constraint / proper transaction |
| "Incrementing version in code before saving is enough." | Version must increment atomically at authoritative source | DB expression / atomic compare-and-update |
| "Fake concurrency passing means DB passes." | Mocks don't simulate real isolation, locks, and commits | Two-connection integration tests on real DB |
| "Putting folders in Clean Architecture order is enough." | Boundaries depend on source dependencies and semantics, not folder names | Audit ports, adapters, composition root, and CAS guarantees |

## 20. Optimistic Locking Implementation Checklist

1. **Protected object is clear:** Does `version` attach to a record, an aggregate, or a coordination point for an invariant?
2. **All write paths consistent:** Do APIs, jobs, admin scripts, and data-mutating migrations use compatible versioning?
3. **Trustworthy expected version:** Does the client pass the version it read; does the server never trust a client-supplied new version?
4. **Atomic check:** Does SQL/document store run CAS with `version` at write time, not check-first then update unconditionally?
5. **Proper version increment:** Does a successful update increment `version` at the authoritative source without overflow or accidental resets?
6. **Distinct results:** Do `UPDATED`, `VERSION_CONFLICT`, `VALIDATION_FAILED`, `NOT_FOUND`, and `unavailable` carry distinct semantics?
7. **Access control:** Are both reads and writes scoped by learner/tenant/role without leaking others' resources?
8. **HTTP conditionals:** If using ETag/`If-Match`, is the strong validator accurate, resource-ID checked, and distinguishing 412/428?
9. **No intent overwrites:** Do conflicted manual edits offer reload/diff/merge UX instead of blind auto-retries?
10. **Controlled retries:** Are retries bounded with backoff when needed, reloading/re-evaluating domain invariants and preventing duplicate side effects?
11. **Separate idempotency:** If a response is lost after commit, can the client safely look up the receipt or replay with the same request ID?
12. **Proper transaction boundary:** When audit/outbox are needed, do all changes commit together and roll back when CAS misses?
13. **No external API calls in prolonged transactions:** Do external side effects use outbox/recovery workflows?
14. **Cross-row invariants:** Do capacity, minimum one coordinator, and unique enrollments have proper shared checkpoints/constraints/isolation?
15. **Use case unit tests:** Are success, stale snapshot, post-read conflict, invalid input, and authorization covered?
16. **Concurrency integration:** Do two concurrent requests/connections with the same version commit at most once, with rollback and constraints verified on a real DB?
17. **Infrastructure errors:** Are timeouts/deadlocks/commit-unknowns prevented from turning into fake conflicts or fake "not found"?
18. **Observability:** Are conflict, retry, and hot-record metrics tracked without logging unnecessary private information?

## 21. Conclusion

**Optimistic locking** uses a precondition on **the observed data version** to prevent operations built on stale snapshots from silently overwriting newer data. The foundation of this guarantee is **atomic compare-and-swap at write time**: `UPDATE ... WHERE version = expectedVersion` or an equivalently effective mechanism. Checking `version` with an `if` before the update statement is not enough.

Following Clean Architecture, the **domain** determines valid values and states; the **use case** accepts the expected version, orchestrates, and returns meaningful conflict results; the **output port** expresses conditional-update commitments; the **persistence adapter** implements CAS and transactions; the **controller/presenter** translates conflicts into user messages or HTTP 409/412 without re-implementing policy. The composition root wires layers per the Dependency Rule.

Handling conflicts does not stop at detecting them. We must choose the right next behavior: **deliberate user comparison/merge** for intentional edits, **bounded retries with domain re-evaluation** for operations with safe semantics, and **idempotency/reconciliation** when it is unknown whether a previous request committed. When changes span multiple rows or systems, add appropriate transactions, constraints, isolation, shared aggregates/versions, or outbox; single-row CAS does not protect every invariant.

**Self-assessment question:** "If two requests both read an old version, can I prove at the database level that two conflicting writes can never both report success, and when a conflict occurs, does the user know what to do next?" If yes, your design protects both **data correctness** and **the meaning of user actions**.

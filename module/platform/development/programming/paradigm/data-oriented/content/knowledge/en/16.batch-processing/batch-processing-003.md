# Separating Load, Transform, Compute, and Write Stages

## 1. A Batch Is Not Just One Giant Loop

In **Data Oriented Programming (DOP)**, data should be represented with explicit contracts, mutable state should be bounded, and processing should be separated from storage. When handling hundreds of thousands or millions of records, the same mindset applies to **batch processing**: breaking a large job into manageable data groups and passing them through stages with distinct responsibilities.

A common design puts everything into one function that opens connections, reads rows, mutates objects, computes scores, writes to the database, and sends notifications. When everything lives in one loop, it becomes hard to tell where an error occurred, which step can be retried, what guarantees correctness, and how much memory is actually used.

Instead, split the work into four stages:

1. **Load:** fetch data from the source along snapshot, cursor, page, or batch boundaries.
2. **Transform:** validate, normalize, and shape data into an internal model with clear contracts.
3. **Compute:** apply business rules over normalized data, preferring pure functions where appropriate.
4. **Write:** persist results, preserve atomicity, handle retries, and update checkpoints.

The goal of this separation **is not to force four separate services or four mandatory allocations**. The goal is to distinguish four responsibilities so they are easy to test and observe; when performance evidence warrants it, loops can be fused inside a kernel while keeping semantic boundaries intact.

### After This Lesson, You Can

- Design a batch pipeline with clear inputs and outputs for each step.
- Specify snapshots, read ordering, cursors, and batch sizes without skipping records.
- Separate validation/normalization from computation formulas.
- Persist results in a way that supports retries and crash recovery.
- Control memory, backpressure, worker counts, processing order, and batch error behavior.
- Measure load, transform, compute, write, and end-to-end costs separately.

The running example is **computing a learner progress projection** from source data: for each learner in a course, we have completed lesson count, total lesson count, and source version; the output is completion percentage and state (`not-started`, `in-progress`, or `completed`). This calculation is concrete enough to clarify all four stages without mixing money, email, or external resources into the core example.

## 2. Data Flow and Responsibility Boundaries

~~~text
                 SOURCE / IMMUTABLE SNAPSHOT
                  (snapshotId, sequence)
                             |
                             v
      +------------------ LOAD -------------------+
      | Read pages, manage cursor, I/O, timeouts  |
      +-------------------------------------------+
                             |
                       Raw rows + metadata
                             |
                             v
      +--------------- TRANSFORM -----------------+
      | Validate schema, normalize IDs & units,   |
      | reject or quarantine invalid records      |
      +-------------------------------------------+
                             |
                         Typed facts
                             |
                             v
      +----------------- COMPUTE -----------------+
      | Pure business rules, projections,         |
      | aggregation, or vector/batch kernels      |
      +-------------------------------------------+
                             |
                    Result rows / changes
                             |
                             v
      +------------------ WRITE ------------------+
      | Transaction, upsert/CAS, checkpoint,      |
      | outbox if external side effects exist     |
      +-------------------------------------------+
                             |
                       DURABLE COMMIT
                             |
                    Next cursor / next batch
~~~

### Contract Table for the Four Steps

| Stage | Input | Output | Side effects | On error |
|---|---|---|---|---|
| Load | Snapshot ID, cursor, page limit | Raw rows and resume position | Database/file/network reads | Bounded retry; never advance checkpoint prematurely |
| Transform | Raw rows | Validated facts | Ideally none | Reject, log error, or quarantine per policy |
| Compute | Valid facts, calculation params | Results/transformations | Ideally none | Stop, report rule error, or return typed error result |
| Write | Results, expected checkpoint | Commit confirmation/metadata | Database writes, outbox | Rollback or idempotent retry/recovery |

**Clarification:** "no side effects" in transform/compute is a design target. If you need to read exchange-rate tables, calculation configs, or the current time, load them as **versioned input data** before computing, rather than letting the compute function read hidden sources on its own.

## 3. Preparing the Data Contract Before Batching

A batch is only valid when each record has a valid shape, identity, and rules. Suppose the source provides:

~~~json
{
  "sequence": 18,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": 4
}
~~~

In this example:

- `sequence` is an increasing sequence number within a **fixed snapshot**, used for pagination and checkpointing, **not** a business ID.
- `courseId` and `learnerId` form the logical key of the projection: `(courseId, learnerId)`.
- `completedLessons` and `totalLessons` are non-negative integers, `completedLessons <= totalLessons`.
- `sourceVersion` is the source data version for the key pair, preventing stale writes from overwriting newer ones.
- The source format guarantees **each key pair appears at most once per snapshot**. Without that guarantee, you must explicitly define how to merge multiple records before upserting.

Desired output:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "completionBps": 7500,
  "state": "in-progress",
  "sourceVersion": 4
}
~~~

`completionBps` is in **basis points**, where `10000` equals 100%. Using integers for ratios keeps APIs and comparisons cleaner than ad-hoc percentage rounding across multiple places.

### 3.1. Business Decisions Must Not Hide in Code

| Question | Example convention | If another product differs |
|---|---|---|
| Total lessons is 0? | `completionBps = 0` and `not-started` | Could choose `not-applicable` or `completed`, must be documented |
| Completed lessons > total? | Data error | Never silently clamp to 100% |
| Same learner in two courses? | Two distinct projections | Composite key must include course |
| Rounding rule? | Round to nearest basis point | Must apply consistently across every batch |
| Source rows change mid-job? | Read an immutable snapshot | Without snapshots, need CDC/high-watermark and consistency strategy |
| What about invalid rows? | Stop batch, do not advance checkpoint | May quarantine and continue if business permits |

A central goal of DOP is turning these choices into a **testable data contract**, rather than letting behavior depend on execution order or how a database returns rows.

## 4. LOAD: Fetching Data via Snapshots, Cursors, and Batch Limits

Load owns knowledge of files, databases, pagination, source authentication, networks, timeouts, and retries. It should not compute projections or persist business outputs.

### 4.1. Why Loading Everything at Once Is Usually Poor

~~~text
SELECT all 8 million rows
       |
       v
Allocate 8 million heap objects
       |
       v
Transform and compute
       |
       v
Write all results
~~~

This approach creates huge memory peaks, heavy GC pressure, difficult recovery when failing near the end, and forces the entire job to finish before releasing data. By contrast, paged reading keeps working sets and per-batch processing durations bounded.

### 4.2. Offset Pagination vs. Keyset Pagination

Offset pagination uses `LIMIT :limit OFFSET :offset`. If the source changes or rows are inserted/deleted before the offset, reading across pages can skip or duplicate rows. Large offsets can also force the database to scan and discard many rows.

Keyset pagination uses a stable sort key:

~~~sql
SELECT sequence, course_id, learner_id,
       completed_lessons, total_lessons, source_version
FROM progress_snapshot_row
WHERE snapshot_id = :snapshot_id
  AND sequence > :last_sequence
ORDER BY sequence ASC
LIMIT :batch_size;
~~~

In this example, `sequence` must be **unique and strictly increasing within the snapshot**. If real-world ordering uses `(updated_at, id)`, the cursor must carry **both fields** and the comparison must match the `ORDER BY` rule; storing only a timestamp risks skipping rows sharing the same timestamp.

### 4.3. A Consistent Snapshot Is What Actually Matters

Keyset pagination **does not create a snapshot by itself**. If source rows are modified or deleted between page reads, a job can mix data from different points in time. Options include:

- Build an immutable input snapshot and attach `snapshotId` to every page.
- Use snapshot isolation / exported snapshots if the database and transaction lifecycle support it; weigh the cost of long-lived transactions.
- Use an immutable log/CDC stream with watermarks and event-handling rules.
- Use source versions and change-detection policies, then restart or reconcile.

**Do not** merely record a timestamp at startup and assume subsequent `SELECT` queries see the same state while the source mutates. You need a real guarantee from the storage engine.

### 4.4. Load Should Return Explicit Metadata

A data page should include, directly or via source contract:

- `snapshotId`: identifier of the captured dataset version.
- `afterSequence`: cursor used to request the page.
- List of rows, ordered by `sequence`.
- `lastSequence` after the page, taken from the final row.
- Row count, byte, or read-time limits.

If an error occurs, **do not advance the checkpoint**. A cursor is considered complete only after that page's results have been durably persisted.

## 5. TRANSFORM: Normalizing Inputs Without Silently "Fixing" Errors

Transform accepts raw rows and returns **typed, contract-immutable facts**. It can convert date formats, normalize units, validate IDs, strip unused fields, or build contiguous columns from objects.

~~~text
RawRow (unknown)
     |
     +-- validate object shape
     +-- validate IDs and ranges
     +-- validate counters and version
     +-- convert units/formats if specified
     |
     v
ProgressFacts (validated, immutable-by-contract)
~~~

### 5.1. Validation Differs from Normalization

**Validation** answers "does this value satisfy the contract?" **Normalization** converts accepted representations into a single canonical form.

Examples:

- Parse an ISO 8601 string with timezone into a timestamp if the schema allows it.
- Convert currency amounts from a declared unit to integer minor units (cents) with a rounding rule.
- Normalize external status codes into a typed union.
- Preserve issued `learnerId` values; do not automatically lowercase or trim IDs if doing so could cause collisions.

Never silently clamp `completedLessons=12`, `totalLessons=10` down to 10 if the contract considers it an error. Masking source defects makes outputs look valid while being factually wrong.

### 5.2. Classifying Invalid Rows

| Error category | Example | Decision to specify |
|---|---|---|
| Malformed shape | Missing `learnerId`, counter is a string | Reject or quarantine |
| Invariant violation | `completedLessons > totalLessons` | Do not compute a fake projection |
| Out of scope | `courseId` belongs to an unauthorized tenant | Reject and check permissions |
| Transient dependency error | Failed to load versioned rules table | Retry the dependency step; do not improvise facts |
| Duplicate key data | Two rows in snapshot with same `(courseId, learnerId)` | Fail or merge via documented rule |

For high-accuracy batches, the safest default is **stopping on the failing page, recording the reason, and not advancing the checkpoint**. If skipping bad rows is allowed, they must go to a durable quarantine tied to the checkpoint boundary; otherwise marking the page "processed" could lose bad rows from remediation and replay.

## 6. COMPUTE: Keeping Business Formulas Independent of I/O

Compute operates on normalized facts. In the progress example, the inputs are two valid counts, and the outputs are basis points and state.

### Benefits of Pure Computation

- Same inputs and rule version produce identical results.
- Requires no database or network to test.
- Can run in parallel over **independent** rows.
- Can change data layouts (AoS, SoA, typed arrays) without altering the contract.
- Eliminates retry reasoning inside functions that just return values.

### 6.1. When Results Depend on the Whole Set

Not every calculation is row-independent. Course-wide average scores, global top 10, percentiles, or distinct counts can depend on data across many pages.

Computing an average per batch and averaging those averages produces wrong answers when batch sizes differ:

~~~text
Batch A: [10, 20]          mean = 15, count = 2
Batch B: [100]             mean = 100, count = 1

Wrong: (15 + 100) / 2 = 57.5
Right: (10 + 20 + 100) / 3 = 43.333...
~~~

For means, retain the `(sum, count)` pair and merge:

\[
(\mathrm{sum}_1,\mathrm{count}_1)
\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2)
\]

Only after scanning the entire source do you compute `mean = sum/count`. This merge operation is mathematically associative; in real floating-point math, addition order can introduce rounding differences, so specify precision rules.

**Classify computations before parallelizing:** independent row maps, filters, mergeable reductions, order-dependent operations, windowed operations, or multi-row dependencies.

## 7. WRITE: Durable, Conditional, and Recoverable Persistence

Write is more than calling `INSERT` or `UPDATE`. It must answer:

1. When is a result considered **successfully written**?
2. If a worker crashes after commit but before receiving the response, does re-running create duplicates?
3. If only half a batch was saved, may the checkpoint advance?
4. If a newer source version was already written, can an older batch overwrite it?
5. If events must also be sent outside the database, how is consistency preserved?

### 7.1. Core Rule: Commit Results and Checkpoint Across the Same Boundary

Suppose a page contains rows with `sequence 101..150`. After transform and compute succeed:

~~~text
BEGIN TRANSACTION
  upsert results for rows 101..150
  update checkpoint from 100 -> 150 IF current checkpoint = 100
COMMIT
~~~

If the transaction rolls back, neither projections nor the checkpoint are considered complete. If the commit succeeds but the network drops the response, the restarted worker reads checkpoint 150 and **does not need to rewrite page 101..150**.

If output and checkpoint cannot share a transaction because they live in different systems, an explicit recovery protocol is required: idempotency keys, outbox/inbox, immutable outputs keyed by batch ID, or an orchestrating state machine. Never claim the entire pipeline is "exactly once" just because a `checkpoint` column exists.

### 7.2. Idempotent Writes

For a projection keyed by `(courseId, learnerId)`, a **versioned upsert** is usually safer than an un-idempotent "increment counter by N."

~~~text
Replay result (course-42, learner-7, sourceVersion=4):
  completionBps = 7500

Upsert 1 -> projection version 4
Upsert 2 -> still projection version 4, same content
~~~

**Idempotency does not mean byte-identical HTTP responses**, nor does it mean the whole system executes only once. It means the business effect of the same intent is not duplicated upon replay.

If the calculation formula changes across algorithm versions, persist **computeVersion / projectionSchemaVersion**, or run a dedicated rebuild job. Two different formulas sharing the same `sourceVersion` must never silently overwrite the same projection without a migration policy.

## 8. TypeScript Example: Four-Step Pipeline with Explicit Contracts

The example below demonstrates **a single worker processing an immutable snapshot**; database interactions sit behind interfaces. It is complete enough to show load, normalize, compute, and commit boundaries without tying to a specific ORM.

### 8.1. Data Types

~~~typescript
type ProgressFacts = Readonly<{
  sequence: number;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: number;
}>;

type ProgressState = "not-started" | "in-progress" | "completed";

type ProgressProjection = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  completionBps: number;
  state: ProgressState;
  sourceVersion: number;
}>;

interface ProgressSource {
  // Rows belong to an immutable snapshot, strictly ordered by sequence.
  // Across the snapshot each (courseId, learnerId) appears at most once.
  loadPage(
    snapshotId: string,
    afterSequence: number,
    limit: number
  ): Promise<readonly unknown[]>;
}

type PageCommit = Readonly<{
  snapshotId: string;
  expectedAfterSequence: number;
  nextSequence: number;
  projections: readonly ProgressProjection[];
}>;

interface ProgressSink {
  // Checkpoint tied to job and snapshot, initialized to 0.
  loadCheckpoint(snapshotId: string): Promise<number>;

  // Transaction: upsert projections + compare-and-swap checkpoint.
  // If checkpoint condition fails, roll back and throw.
  commitPage(page: PageCommit): Promise<void>;
}
~~~

The interfaces expose I/O dependencies explicitly. `ProgressSource` only reads. `ProgressSink` only persists computed results and manages checkpoints. Neither layer secretly sends emails or triggers payments.

### 8.2. Transform: Validating Untrusted Input

~~~typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length > 0 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validCounter(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 && value <= 1_000_000;
}

function normalizeProgress(raw: unknown): ProgressFacts {
  if (!isRecord(raw)) {
    throw new Error("INVALID_ROW: object required");
  }
  if (!Number.isSafeInteger(raw.sequence) ||
      (raw.sequence as number) <= 0) {
    throw new Error("INVALID_SEQUENCE");
  }
  if (!validId(raw.courseId) || !validId(raw.learnerId)) {
    throw new Error("INVALID_COMPOSITE_ID");
  }
  if (!validCounter(raw.completedLessons) ||
      !validCounter(raw.totalLessons)) {
    throw new Error("INVALID_COUNTS");
  }
  if (raw.completedLessons > raw.totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }
  if (!Number.isSafeInteger(raw.sourceVersion) ||
      (raw.sourceVersion as number) < 0) {
    throw new Error("INVALID_SOURCE_VERSION");
  }

  return {
    sequence: raw.sequence as number,
    courseId: raw.courseId,
    learnerId: raw.learnerId,
    completedLessons: raw.completedLessons,
    totalLessons: raw.totalLessons,
    sourceVersion: raw.sourceVersion as number
  };
}
~~~

The example preserves issued IDs rather than forcing case conversion. The **1,000,000** lesson cap keeps basis-point multiplication in compute within JavaScript's safe integer range. In real applications, bounds must derive from business rules and schemas.

### 8.3. Compute: Pure Business Decisions

~~~typescript
function computeProgress(facts: ProgressFacts): ProgressProjection {
  const {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  } = facts;

  // totalLessons = 0 is defined as not-started.
  const completionBps = totalLessons === 0
    ? 0
    : Math.round(completedLessons * 10_000 / totalLessons);

  const state: ProgressState =
    completedLessons === 0 ? "not-started" :
    completedLessons === totalLessons ? "completed" :
    "in-progress";

  return {
    courseId,
    learnerId,
    completedLessons,
    totalLessons,
    completionBps,
    state,
    sourceVersion
  };
}

const facts = normalizeProgress({
  sequence: 18,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceVersion: 4
});

const projection = computeProgress(facts);
// projection.completionBps === 7500
// projection.state === "in-progress"
~~~

The compute function reads neither the clock nor the database, does not mutate inputs, and knows nothing about batch size. That is an essential property: **the same input row yields the exact same output whether it sits on page 1 or page 100**.

### 8.4. Orchestration: Load → Transform → Compute → Write

~~~typescript
type RunSummary = Readonly<{
  processedThisRun: number;
  lastSequence: number;
}>;

async function runProgressJob(
  snapshotId: string,
  source: ProgressSource,
  sink: ProgressSink,
  batchSize = 1000
): Promise<RunSummary> {
  if (!validId(snapshotId) ||
      !Number.isSafeInteger(batchSize) ||
      batchSize < 1 || batchSize > 10_000) {
    throw new Error("INVALID_JOB_CONFIG");
  }

  let cursor = await sink.loadCheckpoint(snapshotId);
  if (!Number.isSafeInteger(cursor) || cursor < 0) {
    throw new Error("INVALID_CHECKPOINT");
  }
  let processedThisRun = 0;

  while (true) {
    // 1. LOAD: read past cursor from the same immutable snapshot.
    const rawPage = await source.loadPage(snapshotId, cursor, batchSize);
    if (rawPage.length === 0) {
      return { processedThisRun, lastSequence: cursor };
    }
    if (rawPage.length > batchSize) {
      throw new Error("SOURCE_PAGE_TOO_LARGE");
    }

    // 2. TRANSFORM: validate the entire page before writing any row.
    const factsPage = rawPage.map(normalizeProgress);
    let previousSequence = cursor;
    const pageKeys = new Set<string>();
    for (const row of factsPage) {
      if (row.sequence <= previousSequence) {
        throw new Error("SOURCE_ORDER_VIOLATION");
      }
      previousSequence = row.sequence;

      // Composite key independent of delimiter characters in IDs.
      const pair = JSON.stringify([row.courseId, row.learnerId]);
      if (pageKeys.has(pair)) {
        throw new Error("DUPLICATE_SOURCE_PAIR_IN_PAGE");
      }
      pageKeys.add(pair);
    }

    // 3. COMPUTE: each row is independent, no I/O.
    const projections = factsPage.map(computeProgress);

    // 4. WRITE: persist results and checkpoint in ONE transaction.
    const nextSequence = factsPage[factsPage.length - 1].sequence;
    await sink.commitPage({
      snapshotId,
      expectedAfterSequence: cursor,
      nextSequence,
      projections
    });

    // Advance in-memory cursor ONLY AFTER commit confirms.
    cursor = nextSequence;
    processedThisRun += projections.length;
  }
}
~~~

**Critical preconditions:**

- `loadPage` returns rows sorted strictly ascending by `sequence`, without duplicates or rows outside the snapshot.
- The source guarantees `(courseId, learnerId)` uniqueness **across the whole snapshot**, not just within one page. `pageKeys` above catches page-level errors; snapshot-wide checks require source constraints or a broader deduplication mechanism.
- `commitPage` must execute using a transaction / compare-and-swap, not two separate write calls.
- A job has **one worker owning the checkpoint at a time**, or must use a lease/CAS to resolve contention. The example chooses one worker for clarity.
- If `commitPage` errors after a timeout, the process **does not guess** whether commit succeeded. Restart, load the durable checkpoint, and resume from there.

This example illustrates **interface and driver design**; concrete integration with PostgreSQL, queues, or files is an infrastructure dependency requiring separate integration tests. The code does not claim transactional guarantees if the `ProgressSink` implementation violates the contract.

## 9. Illustrative SQL: Atomic Projection Upsert and Checkpoint

Suppose the database contains a projection table with a composite key and a checkpoint table created for jobs:

~~~sql
CREATE TABLE learner_progress_projection (
  course_id VARCHAR(128) NOT NULL,
  learner_id VARCHAR(128) NOT NULL,
  completed_lessons INTEGER NOT NULL,
  total_lessons INTEGER NOT NULL,
  completion_bps INTEGER NOT NULL,
  state VARCHAR(20) NOT NULL,
  source_version BIGINT NOT NULL,
  PRIMARY KEY (course_id, learner_id)
);

CREATE TABLE batch_checkpoint (
  job_id VARCHAR(128) NOT NULL,
  snapshot_id VARCHAR(128) NOT NULL,
  last_sequence BIGINT NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
  PRIMARY KEY (job_id, snapshot_id)
);
~~~

This is an illustrative schema; production needs CHECK constraints, foreign keys, tenant scoping, auditing, and indexes depending on the system. A job/snapshot checkpoint starts with `last_sequence = 0`; orchestrating code must know the exact `job_id` being run.

### 9.1. Conditional Upsert by Source Version

PostgreSQL syntax example for **one** projection:

~~~sql
INSERT INTO learner_progress_projection (
  course_id, learner_id,
  completed_lessons, total_lessons,
  completion_bps, state, source_version
)
VALUES (
  :course_id, :learner_id,
  :completed_lessons, :total_lessons,
  :completion_bps, :state, :source_version
)
ON CONFLICT (course_id, learner_id) DO UPDATE
SET completed_lessons = EXCLUDED.completed_lessons,
    total_lessons = EXCLUDED.total_lessons,
    completion_bps = EXCLUDED.completion_bps,
    state = EXCLUDED.state,
    source_version = EXCLUDED.source_version
WHERE learner_progress_projection.source_version <= EXCLUDED.source_version;
~~~

**Assumption to understand:** if the same source version is replayed, compute must be **deterministic and use the same algorithm version**. The `<=` condition permits rewriting the identical result, so it must not be used to "count processing runs" or emit extra side effects on every upsert. If a newer version is already stored, an older snapshot will not overwrite it.

When using a multi-row PostgreSQL `INSERT ... ON CONFLICT` statement, the input rows must have unique composite keys within that statement. Two input rows targeting the same destination key in one command can cause an error; the source guarantee of "one row per pair" prevents this.

### 9.2. Updating the Checkpoint via Compare-and-Swap

After upserting **all projections for the page** inside the same transaction:

~~~sql
UPDATE batch_checkpoint
SET last_sequence = :next_sequence,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id
  AND snapshot_id = :snapshot_id
  AND last_sequence = :expected_sequence;
~~~

You must verify that **exactly one row** was updated; if 0 rows matched, the checkpoint changed or the job ID was wrong, so **ROLLBACK** the entire transaction rather than committing projections alone.

~~~text
BEGIN
  upsert all rows of the page
  compare-and-swap checkpoint (expected -> next)
  verify checkpoint updated row count = 1
  COMMIT

If any step fails:
  ROLLBACK
~~~

You cannot reason about transactions/concurrency from two SQL statements standing in isolation. **The sink implementation must wrap them in the same transaction** and check all conditions before commit. Isolation/locking behavior, deadlock retries, and per-transaction row limits depend on the database.

### 9.3. When Results Must Be Sent to Another System

If you also publish a "progress updated" notification to a broker, you can write an **outbox event** in the same transaction as the projections and checkpoint. After commit, a separate worker publishes the event with a stable `eventId`. Consumers must deduplicate, because the outbox worker may publish successfully and crash before marking `published`.

An outbox ensures business state and publication intent are committed together; **it does not guarantee single delivery by the broker**. Emails, payments, or webhooks still require idempotency/reconciliation for external side effects.

## 10. Checkpoints, Retries, and Crashes: Knowing How Far a Page Got

A safe checkpoint answers: **"Which data already has durable outputs and can be skipped upon restart?"**

| Failure point | Projection written? | Checkpoint written? | Action on restart |
|---|---|---|---|
| Before load | No | No | Read from old checkpoint |
| During load | No | No | Retry load with same snapshot/cursor |
| During transform/compute | No | No | Fix root cause; do not skip bad rows |
| Inside transaction before commit | Rolled back with transaction | Rolled back | Re-read and reprocess the page |
| After commit, response lost | Written | Advanced | Read new checkpoint, continue from next page |
| While publishing outbox | DB committed | Advanced | Retry publish with same event ID; consumer dedups |

**Core condition:** if the checkpoint advances before projections are durable, data will be permanently skipped. If projections commit before the checkpoint advances, replay occurs; the writer must be idempotent or use explicit deduplication.

### 10.1. Classified Retries

| Error | Retry same request? | Reason |
|---|---|---|
| Source read timeout | Bounded, with same cursor/snapshot | Does not mutate already-processed data |
| Transient DB connection or deadlock | Yes, after rollback and re-reading checkpoint | Avoid repeating non-idempotent side effects |
| Schema/bad-row error | Do not retry blindly | Input will not heal itself |
| Insufficient permissions | Do not retry continuously | Permissions or configuration must be fixed |
| Source snapshot deleted/expired | Re-initialize job or run recovery procedure | Old cursor is no longer valid |
| Checkpoint CAS mismatch | Read current state, resolve contention | Another worker may have already committed the page |

Retries need caps, exponential backoff, jitter, and correlation/job ID logging. Unbounded retries can overload systems or allow persistent errors to spin indefinitely without alerts.

## 11. Single-Row Errors and Partial-Success Policies

A batch of 1,000 rows has a schema error on row 999. There are three policy groups:

### Policy A — All-or-Nothing Per Page

Validate everything before writing. If any row is invalid, write neither the page nor the checkpoint. Suitable when data accuracy is strict and the source must fix errors.

### Policy B — Quarantine Bad Rows

Write invalid rows and reasons to a quarantine area with stable IDs; continue processing valid rows. **The checkpoint only advances once both valid outputs and quarantine records are durably stored** per protocol. There must be a way to replay rows after fixing errors without duplicating on retry.

### Policy C — Partial Success

The writer accepts and writes individual results, returning success/failure lists. This is a different contract: a single page cursor cannot advance past failed rows unless there is a way to recover them later. Per-record checkpoints, retry queues, or unfinished-ID lists are required.

No single policy fits every system. However, **never silently drop invalid rows and mark the page succeeded** when business rules require processing all records.

### 11.1. Atomic Boundaries Need Not Cover the Whole Job

A 20-million-row job may span thousands of transactions. **Atomic per-page** means each committed page is durable; it does not mean the entire job appears to consumers all at once.

If downstream may only see projections after the **entire job finishes**, write into staging tables keyed by `jobId/snapshotId`, verify row counts/checksums, and then **publish a version/manifest atomically**. Readers then use the published version rather than reading live staging tables mid-build.

## 12. Batch Size and Memory: Bigger Is Not Always Better

Small batches incur high per-page overhead: more round-trips, transactions, and function calls. Large batches amortize overhead but expand working sets, temporary buffers, lock durations, and retry cost on page errors.

Estimation model:

\[
T(B) \approx
\left\lceil \frac{N}{B}\right\rceil
\times T_{\mathrm{fixed\ per\ batch}}
+ N\times T_{\mathrm{per\ row}}
+ T_{\mathrm{contention}}(B)
\]

Where:

- `N` is total row count.
- `B` is rows per batch.
- `T_fixed` is fixed per-page overhead, e.g., round-trip/transaction.
- `T_per_row` is per-row processing cost under test conditions.
- `T_contention(B)` captures costs scaling with batch size, such as GC, cache misses, locks, or write amplification.

This is a mental model, **not an exact predictive formula**. Real-world terms are not strictly linear; batch size and cache hit rates can shift latency abruptly.

### 12.1. Estimating Peak Memory

If a 5,000-row batch averages 200 raw bytes, 100 fact bytes, and 100 projection bytes, modeled temporary payload is:

\[
5{,}000\times(200+100+100)=2{,}000{,}000\ \text{bytes}.
\]

2 MB is **illustrative**, omitting object headers, intermediate arrays, spare capacity, serialization, DB drivers, and GC. In a pipeline chaining three array-allocating `map()` calls, peak heap can be noticeably higher. In runtimes with large object overhead, profile with real tools.

### 12.2. Batch Size Test Matrix

| Batch size | Potential advantages | Risks to measure |
|---:|---|---|
| 100 | Short per-batch duration, low memory | Many round-trips and transactions |
| 1,000 | Baseline reference balance | Depends on per-row size |
| 10,000 | Low per-page overhead | Larger heap, longer locks/rollbacks |
| 100,000 | Fits some streaming kernels | May exceed payload/transaction limits and spike p95 |

These tiers are solely for **experiment design**, not canned production recommendations. With variable-length strings/binary fields, bound by **byte count** and row count together rather than count alone.

## 13. Backpressure: Reading Pace Must Match Writing Pace

In a pipeline with asynchronous stages, Load can outpace Write. Reading ahead unboundedly creates:

~~~text
LOAD  ------ 10,000 pages/sec ------> queue
WRITE <-----    500 pages/sec ------- queue keeps growing
~~~

The queue grows continuously until memory runs out or the system degrades severely.

**Backpressure** forces producers to slow down when consumers fall behind. Approaches include:

- Using a bounded queue capped by batch count/bytes.
- Loading the next page only after the sink commits the current page (simple sequential pipeline).
- Using a semaphore to cap in-flight batches.
- Setting timeouts and total memory caps for in-flight tasks.
- Monitoring queue depth and per-stage wait times; lowering concurrency when Write saturates.

### 13.1. Multiple Logical Stages Do Not Imply Multiple Buffers

A pipeline can maintain **four logical boundaries** while executing transform/compute directly on each chunk as loaded. Avoid creating intermediate queues/arrays unless they usefully overlap I/O with compute or provide needed isolation.

The condition for fusing loops is that **semantics remain unchanged**: data is still validated, computations yield identical results, and the sink still receives complete pages per contract.

## 14. Optimizing Layout, Locality, and SIMD in Each Stage

Batch processing aligns well with data-oriented thinking because it organizes data into **sequentially scannable blocks**. However, each stage has a different access pattern:

| Stage | Typical access pattern | Optimization direction |
|---|---|---|
| Load | Sequential file/DB reads, row or column decoding | Prefetch, paging, I/O batching, project only needed fields |
| Transform | Validate/normalize individual values | Minimize allocations, typed arrays, batch validation |
| Compute | Scan/blend/sum many uniform values | SoA, blocking, SIMD, parallel reduction when suitable |
| Write | Key/index writes, transactions, serialization | Batch insert/upsert, prepared statements, bounded transactions |

### 14.1. AoS, SoA, and Hybrid Layouts

**AoS (Array of Structures)** is convenient when processing full records, such as computing projections needing `completedLessons`, `totalLessons`, and IDs together.

**SoA (Structure of Arrays)** can help when compute scans millions of counters without needing IDs on each arithmetic operation, or when targeting SIMD:

~~~text
AoS:
  row0: [id0, completed0, total0]
  row1: [id1, completed1, total1]
  row2: [id2, completed2, total2]

SoA:
  ids:       [id0, id1, id2]
  completed: [  3,   6,   2]
  total:     [  8,   8,  10]
~~~

For a kernel needing only two numeric columns, SoA reduces irrelevant bytes loaded and aids vectorization. Yet converting AoS → SoA → AoS for small batches can cost more than it saves. Measure **both conversion and end-to-end time**, not compute alone.

### 14.2. Ordering and SIMD Notes

- Independent per-row maps batch easily.
- Reductions can parallelize when the combiner is associative and arithmetic tolerance is acceptable.
- Floating-point addition order and FMA can alter rounding; never assume bitwise-identical output by default.
- Invalid rows must not be skipped just because SIMD masking is awkward.
- SIMD does not accelerate operations dominated by network or database latency.

**Do not optimize the Compute stage before measuring.** If Write takes 80% of total time, doubling Compute speed yields very limited end-to-end improvement.

## 15. Conditions for Parallelization

A batch of independent map operations can be split across workers. Yet parallelization alters ordering, memory control, checkpointing, and write contention.

### 15.1. Splitting by Independent Pages

If two pages write to **disjoint target key sets**, they can run in parallel. If pages mutate the same key or require an ordered running sum, a coordination protocol is needed.

### 15.2. A Single Checkpoint Must Not Skip Over "Holes"

Suppose page 1 covers sequence 1–100 and page 2 covers 101–200. Page 2 commits first while page 1 is still failing. **Do not set checkpoint = 200** if restarting would skip page 1.

Two strategies:

1. **In-order commit:** compute in parallel, but the writer advances the checkpoint only across the contiguous completed prefix.
2. **Per-partition/per-page state:** persist which pages finished; on restart, read unfinished pages, advancing the prefix watermark once all prior pages complete.

With multiple workers, job leases or conditional checkpoints are also needed to stop two workers from believing they own the same page. If output order carries business meaning, preserve it per contract.

### 15.3. Cross-Batch Aggregation Issues

If each worker computes `sum, count` for a partition, final results can be merged. But if workers add directly into a summary row and retry after timeouts, **double-counting** occurs.

A safer approach writes **partial results keyed uniquely by `(jobId, partitionId)`** and merges committed partials; or uses transactions + dedup markers so each partition contributes once by ID.

## 16. Observing and Measuring Per-Stage Performance

A four-stage pipeline offers operational visibility: you can tell where the job is slow instead of just seeing high total runtime.

| Metric | What it measures | Why it helps |
|---|---|---|
| `load_ms` / `rows_loaded` | Load duration and row count | Detects slow queries, poor pagination |
| `transform_ms` / `invalid_rows` | Normalization cost and error rate | Detects schema errors, parse overhead |
| `compute_ms` / `rows_computed` | Kernel duration | Evaluates SoA/SIMD/batching |
| `write_ms` / `rows_committed` | Transaction and upsert duration | Detects lock/index contention |
| `checkpoint_lag` | Progress relative to source/snapshot | Tracks progress and catch-up speed |
| `retry_count` / `CAS_conflict` | Retry and conflict counts | Reveals transient errors or worker contention |
| `queue_depth` / `inflight_bytes` | Backlog between stages | Controls backpressure and memory |
| `peak_heap` / `GC_pause` | Memory and stop-the-world pauses | Catches oversized batches or excessive allocations |

### 16.1. Do Not Confuse Total Time with Sum of Stage Times

In a sequential pipeline, total time roughly equals the sum of stages plus overhead. When I/O and compute overlap, end-to-end wall-clock time can be **less than the sum of stage durations** because stages run concurrently on different batches.

Conversely, per-page latency and total job throughput are distinct metrics. With queues, queue wait can exceed compute time. Report both **end-to-end wall-clock time** and **per-stage durations**, along with succeeded row counts.

### 16.2. Logging and Traceability

Log `jobId`, `snapshotId`, start/end cursors, row counts, error counts, stage, duration, and error codes. Do not log personal data, sensitive details, or unnecessary full payloads.

A single "job failed" log line is insufficient for recovery. Diagnostics require knowing which page failed, whether the error is data or infrastructure, which checkpoint committed, and which operations are safe to rerun.

## 17. Testing the Four Stages and Recovery

Design tests in layers:

### 17.1. Pure Tests for Transform and Compute

~~~typescript
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const valid = normalizeProgress({
  sequence: 1,
  courseId: "C",
  learnerId: "L",
  completedLessons: 3,
  totalLessons: 4,
  sourceVersion: 2
});
const result = computeProgress(valid);

assert(result.completionBps === 7500, "Wrong basis points");
assert(result.state === "in-progress", "Wrong state");
assert(
  computeProgress({ ...valid, completedLessons: 0 }).state === "not-started",
  "Wrong not-started case"
);
assert(
  computeProgress({ ...valid, completedLessons: 4 }).state === "completed",
  "Wrong completed case"
);
~~~

Add tests for `totalLessons=0`, null/wrong types, negative numbers, overflow, whitespace in IDs, and excessive lengths. For Unicode data, define compatible ID and encoding rules.

### 17.2. Load Contract Tests

- Pages are sorted strictly ascending by `sequence`.
- Cursor `afterSequence` excludes already-processed rows accurately.
- The final page may contain fewer than `batchSize` rows.
- Source remains unchanged across the snapshot; test mutating live data outside the snapshot and confirm consistent reads.
- No duplicate key pairs across pages within the same snapshot if uniqueness is contracted.
- Page size limits and timeouts behave as specified.

### 17.3. Sink and Crash Tests

1. Initialize checkpoint 0 and a 2-page source.
2. Write page 1; verify projections and checkpoint commit together.
3. Inject an error before page 2 commit; verify neither page 2 projections nor checkpoint commit.
4. Restart from checkpoint; only process the unfinished page.
5. Simulate lost response **after commit**; rerun and confirm no duplicate projections or side effects.
6. Have two workers race on the same checkpoint; one must encounter a CAS conflict rather than silently overwriting.
7. Write an older `sourceVersion` against an existing projection; verify newer data is not rolled back.

### 17.4. Property Test Across Varying Batch Sizes

A strong invariant for **row-wise map** jobs is:

> Given the same snapshot, same algorithm version, and no errors, final output must be identical for batch size 1, 10, 1,000, or any other valid batch partitioning.

If changing batch size alters results, logic may depend erroneously on batch boundaries, accumulate insufficient state, process out of order, or round inconsistently.

## 18. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Loading entire source into one huge array | Peak memory and GC spike, hard recovery | Read in bounded pages/chunks |
| Using OFFSET over a changing source | Skipped or duplicated records | Stable snapshot and keyset cursor |
| Thinking a cursor alone gives consistency | Pages see different source states | Protect snapshot/version |
| Transform querying DB or current clock | Hidden-state dependency, hard to test/retry | Pass dependencies in as data |
| Silently clamping bad counters | Masks source bugs and corrupts business data | Validate, error/quarantine |
| Compute mutating state itself | Hard to isolate retries and unit test | Pure functions and explicit sink |
| Writing checkpoint before durable results | Data loss on crash | Same transaction or recovery protocol |
| Retrying increments without dedup | Doubled results | Idempotent upsert or partial IDs |
| Advancing checkpoint past uncommitted pages | Leaves "holes" under parallel processing | Prefix checkpoint or per-page tracking |
| Mixing rule versions in projections | Non-reproducible results | Version inputs/configs/algorithms |
| Measuring Compute while ignoring Load/Write | Optimizing the wrong bottleneck | Measure end-to-end and per stage |
| Oversized batches | Long locks, OOM, costly retries | Bound rows/bytes/time |
| Unbounded prefetching | Queues swell and exhaust RAM | Backpressure, bounded buffers |
| Using SoA everywhere | Conversion cost may exceed gains | Compare on same workload / measure |
| Multiple workers updating same key uncoordinated | Races / lost updates | Partition by key, CAS, transactions |
| Treating outbox as exactly-once delivery | Messages may still redeliver | Idempotent consumers |
| Confusing null with missing fields | Wrong calculation and update rules | Clear schema, strict validation |
| Skipping post-commit crash tests | Retries can duplicate effects | Fault injection + integration tests |

## 19. Step-by-Step Batch Processing Design Process

**Step 1 — Write the job contract.** What does the job create/update? What is the unique key? Must final output appear as a global snapshot or are per-page updates acceptable?

**Step 2 — Pick a stable source.** Snapshot, immutable log, or versioned protocol. Define ordering, cursor, page size, and bounds.

**Step 3 — Split the four responsibilities.** Load reads, Transform normalizes, Compute calculates, Write commits. Specify inputs, outputs, and errors per stage.

**Step 4 — Classify independent vs. cumulative calculations.** For global aggregates, pick matching reducers/partial results and merge rules; never assume pages stand alone.

**Step 5 — Design recoverable writes.** Idempotency, conditional upserts, checkpoints, and transactions; for external systems, use outbox/workflows.

**Step 6 — Set resource budgets.** Cap rows/bytes, concurrency, queue depth, timeouts, and peak memory.

**Step 7 — Build failure-mode tests.** Bad rows, empty pages, timeouts, rollbacks, lost post-commit responses, worker contention, and source version shifts.

**Step 8 — Measure per-stage baselines.** Load/Transform/Compute/Write times, end-to-end throughput, p95, memory, and retries. Locate real bottlenecks.

**Step 9 — Optimize selectively.** Batch size, vectorization, SoA, prefetch, bulk upsert, parallelism, or stage fusion; verify correctness after every change.

**Step 10 — Operate and reconcile.** Monitor checkpoints, read/written/quarantined counts, checksums, backlog, SLOs, and snapshot replay capability.

## 20. Practice Exercises

### Exercise A — Identifying Side-Effect Boundaries

Given a single function that reads CSV rows, parses numbers, computes scores, calls a notification API, and writes to a database, split it into Load/Transform/Compute/Write. Indicate which step becomes pure, which needs retries, and which needs a transaction.

**Passing criteria:** computation never touches files/databases; external notifications do not duplicate unintentionally during write retries.

### Exercise B — Pagination and Snapshots

A table has rows with `sequence = [1, 2, 4, 7, 8]`. With `batchSize = 2`, write out the keyset pagination cursor values and returned pages. Then explain what happens if rows are deleted or inserted between reads without a consistent snapshot.

**Verification hint:** pages are `[1,2]`, `[4,7]`, `[8]`; cursors after each page are `2, 7, 8`, not the number of rows read.

### Exercise C — Varying Batch Size

Write a program running `normalizeProgress` and `computeProgress` over the same 1,000 rows split into batches of 1, 7, 128, and 1,000. Compare the final projection set by composite key.

**Passing criteria:** all batch sizes produce identical results; invalid records follow a consistent policy.

### Exercise D — Crashes and Idempotency

Simulate two pages: 1–100 and 101–200. Worker commits page 1, starts page 2, and crashes before commit; in another run, crash after page 2 commits but before receiving the acknowledgment. Describe the projection/checkpoint table state in each case and how restart behaves.

**Passing criteria:** no pages skipped; replay never duplicates business effects.

### Exercise E — Multi-Batch Aggregation

Given two score batches `[10, 20]` and `[100]`, compute the exact mean using `(sum, count)`, then describe how to store partial results so retries do not double-count a batch. Try changing how batches are split.

**Passing criteria:** result stays unchanged across splits, partial results carry stable IDs, and merge rules are explicit.

### Exercise F — Picking Batch Size by Measurement

On 2 million rows, measure `batchSize` at 100, 1,000, 5,000, and 20,000. Record per-stage times, end-to-end throughput, peak heap, per-page latency, transaction count, and retries. Build a decision table for a memory-constrained app.

**Passing criteria:** do not select a batch size merely because Compute is fastest; include Write, backpressure, and failure resilience.

### Exercise G — Parallelizing Without Skipping Pages

Given four pages: sequence 1–100, 101–200, 201–300, and 301–400. Two workers compute in parallel; page 3 finishes before page 2. Design per-page tracking or a prefix-advancing writer so the checkpoint never jumps past uncommitted pages.

**Passing criteria:** the checkpoint only reflects the completed prefix; missing pages are retried accurately.

## 21. Self-Assessment Checklist

- [ ] Load, Transform, Compute, and Write have clear input/output contracts.
- [ ] No hidden side effects inside computations that can be written purely.
- [ ] Source is read from a consistent snapshot/version.
- [ ] Cursor has a stable ordering and never skips rows across pages.
- [ ] Transform validates schema, identity, units, and invariants.
- [ ] Compute returns identical outputs for the same data and rule version.
- [ ] Row-independent computations are distinguished from cross-batch aggregates.
- [ ] Writer uses upsert/conditional writes and idempotency where needed.
- [ ] Projections and checkpoints commit across the same boundary or have an equivalent recovery protocol.
- [ ] On post-commit timeout, the system never assumes the operation did not occur.
- [ ] Bad rows have an explicit stop/quarantine/partial-success policy.
- [ ] Batch size and queue/in-flight limits match RAM and realistic loads.
- [ ] Parallelism prevents checkpoints from leaping over uncommitted pages.
- [ ] Layout/SoA/SIMD optimizations happen after measurement without changing data contracts.
- [ ] Metrics and logs exist per stage, checkpoint, retry, and total duration.
- [ ] Tests cover crashes, retries, concurrent writes, varying batch sizes, and aggregates.
- [ ] Tests and benchmarks use representative workloads, capturing I/O, GC, and conversion costs.

## Conclusion

**Separating load, transform, compute, and write** turns batch processing into a workflow with clear contracts and recovery points. Load manages sources and cursors; Transform guards data quality; Compute applies explicit rules; Write decides when results and checkpoints truly become durable.

This design bridges both sides of data-oriented programming: **correctness** via controlled state, write ownership, and invariants; and **performance** via chunking, locality, SoA, batching, parallel execution, and SIMD when workloads permit. Start from contracts and recovery tests, measure real stage bottlenecks, and optimize without altering the meaning of the data.

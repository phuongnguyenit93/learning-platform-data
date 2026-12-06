# Determining When Results Are Allowed to Be Visible

A sales pipeline reads 10 million transactions, normalizes category codes, filters out error records, joins reference tables, computes daily revenue, and writes the results to a database. After processing 90% of the data, the summary table already has thousands of valid rows. **Should the dashboard be allowed to read that table right away?** If the dashboard reads while a worker is halfway through writing, users may see a report with missing revenue. If a batch writes successfully but final validation fails, should the saved data be considered an official report? In streaming, the 10:05 window total has been emitted, but at 10:06 a late event arrives: when is that total actually "final"?

To answer this, we need to distinguish **processing completion**, **durable write**, **commit**, **business eligibility**, **publication**, **read visibility**, and **final result**. These milestones can differ. Data already sitting on disk is not necessarily allowed to be displayed; conversely, an early displayed report can be valid if it is labeled **provisional** and downstream knows it may change.

This lesson belongs to the **Output Publication** chapter of the **DATA_PROCESSING** module. We will design the visibility contract for a pipeline that normalizes, filters, transforms, groups, joins, and aggregates using Java Collections/Stream API; while also applying it to batch, streaming, distributed processing, keyed state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **internal progress**, **durable write**, **transaction commit**, **publication**, and **consumer visibility**.
2. Identify the prerequisites before a result becomes visible: sufficient data, contract verification, correct version, durable commit, and quality policy.
3. Design states such as `STAGING`, `PROVISIONAL`, `FINAL`, `REVISED`, or an equivalent versioning model with clear read permissions.
4. Use **staging + atomic publication pointer/manifest** so readers do not observe a partially written dataset.
5. Distinguish **atomic visibility** from **exactly-once effect**, isolation level, idempotency, and business correctness.
6. Publish streaming results by event time, watermark, allowed lateness, and upsert/retraction emissions.
7. Design result keys, revisions, effective time, publication time, and consumer contracts to avoid double-counting snapshots.
8. Write Java 17 code illustrating immutable snapshots and visibility version transitions according to publication conditions.
9. Test failures before/after commit, concurrent readers, data corrections, multiple partitions, and publication thresholds.

## 2. Publication Is a Separate Boundary in the Data Lifecycle

Consider a daily revenue summary for day D:

```text
READ    -> NORMALIZE -> FILTER -> JOIN -> AGGREGATE
             -> STAGE OUTPUT
             -> VALIDATE / RECONCILE
             -> COMMIT PUBLICATION
             -> CONSUMERS READ
```

At each milestone, we can state something different:

| Milestone | What Is True at That Milestone | What **Cannot** Yet Be Inferred |
|---|---|---|
| Event read | Worker has received the payload | Event has been processed or committed |
| Computed in RAM | Internal total has been updated | State survives a crash |
| Written to staging | Output exists in a temporary area | Users are allowed to see it |
| Transaction committed | A group of operations is durable within the transaction scope | The entire day/partition is complete |
| Quality gate PASS | Result meets defined checks | Publication pointer has switched |
| Published | A version is designated as the visible version | Data is permanently free of corrections |
| Consumer read | Consumer saw the version per its protocol | Every consumer has processed or ACKed it |

**Core rule:** internal processing state must not automatically become public visibility state. Publication is a **decision backed by a contract and evidence**, not merely the moment the processing loop finishes.

### 2.1. Four Time Axes

An event or snapshot can carry:

- **Event time:** when the event occurred in the business domain.
- **Processing time:** when the operator executes.
- **Commit time:** when state/output is durably committed in a transactional system.
- **Publication time:** when the version is released to readers.

For example: a transaction occurred at 09:59, was processed at 10:04, the sink committed at 10:04:02, and the daily report was published at 10:15 after reconciliation. You must not use `processingTime=10:04` to infer that the report was definitely published, nor use `publicationTime` in place of `eventTime` when assigning windows.

### 2.2. Physical Availability Differs from Read Visibility

A file sitting in an object store or a row sitting in a table does not mean the dashboard should pull it into a report. A system can use:

1. Access permissions restricting **staging** to workers only.
2. A **publication index/pointer** table indicating which snapshot is currently active.
3. Consumer queries that go only through a **published view**.
4. Snapshot metadata containing `status`, `revision`, `quality`, and `sourceScope`.

To guarantee this, **all consumers under the contract** must read via the publication pointer or an equivalent snapshot protocol. If users still query the staging table directly, the publication boundary is merely a convention rather than a technical guarantee.

## 3. What Must a "When Visible" Contract Define?

A minimal output contract:

| Attribute | Example | Question It Must Answer |
|---|---|---|
| `datasetId` | `daily-sales` | Which dataset is being published? |
| `logicalScope` | `2026-11-29` | Which day, window, or partition? |
| `sourceSnapshot` | `batch-snapshot-042` | At which version was the source pinned? |
| `logicVersion` | `sales-v3` | Which normalize/join/aggregate rules apply? |
| `referenceVersion` | `products-v8` | Which reference version was used for join/FX? |
| `expectedUnits` | 20 partitions | How is scope completeness defined? |
| `completedUnits` | 20 | Which units have committed? |
| `errorPolicy` | QUARANTINE max 0 under this contract | Is missing data allowed? |
| `validation` | sum/count/schema/uniqueness PASS | Which verification checks are mandatory? |
| `visibility` | `PROVISIONAL` or `FINAL` | How should readers interpret the result? |
| `revision` | 3 | Which version does the new version replace? |
| `publicationId` | `pub-20261129-r3` | Idempotency and audit for publication |
| `effectiveAt` and `publishedAt` | Business time and release timestamp | Distinction between effective time and announcement |
| `readerContract` | Query active snapshot; do not read staging | Who sees what and under which isolation? |

**Do not infer "everything is processed" from the number of finished workers without defining the required set of units.** A job with 19/20 partitions succeeded cannot be marked FULL just because all running workers have stopped.

### Three Decision Questions

1. **Is the scope complete?** Have the required source partitions, events, and reference snapshots been processed per policy?
2. **Is the result correct?** Do validation, dedup, join cardinality, currency/unit, checksum, quality budget, and reconciliation pass?
3. **Is it safely published?** Has the sink durably committed, has the version switched atomically, are consumers prevented from seeing half-written data, and is there a recovery path if publish fails?

Only when all three are proven to the required level can we call an output **published FINAL**. If the business allows early visibility, there must be a **separate PROVISIONAL contract**.

## 4. Lifecycle States and Visibility Permissions

A pragmatic model:

| State | Purpose | Who Can View? | Can It Be Modified? |
|---|---|---|---|
| `BUILDING` | Operators are producing the result | Worker/job owner | Yes |
| `STAGING` | Output is written to a temporary area, awaiting verification | Validator/owner | Can be replaced or aborted |
| `VALIDATED` | Passed the check suite, awaiting publish decision | Publisher | Should not modify data already signed off by validation |
| `PROVISIONAL` | Released **provisionally** with explicit scope/completeness | Consumers allowing provisional data | May be replaced by a new revision |
| `FINAL` | Released according to the contract's completeness threshold | Official reporting consumers | Fixed via a **new revision/correction**, never silently mutated |
| `REVOKED` / `SUPERSEDED` | Version is no longer the active choice | Audit/replay per permissions | Preserve provenance, do not use as current |
| `FAILED` / `BLOCKED` | Ineligible for publication | Owner/investigation | Must not be displayed as a successful result |

Not every system must use these exact names. However, there must be a **clear separation** between data being built, data eligible for publication, provisional data, final data, and old superseded data.

### 4.1. FINAL Does Not Necessarily Mean Never Changing

`FINAL` usually means: *at publication time, this version met the defined completeness threshold*; it does not necessarily promise there will never be a regulatory adjustment or supplemental transaction.

If a historical correction is discovered:

```text
FINAL revision=2 -> correction approved
                  -> STAGING revision=3
                  -> validate revision=3
                  -> FINAL revision=3 published
                  -> revision=2 becomes SUPERSEDED
```

Consumers need to clearly define whether they are viewing **current revised final** or **as-published at a previous time**. Never silently overwrite old rows if issued reports need to be reproduced.

### 4.2. PROVISIONAL Needs Explicit Bounds

A provisional result should expose:

```text
status            = PROVISIONAL
scope             = sales/2026-11-29
revision          = 1
completedUnits    = 18
expectedUnits     = 20
quarantinedEvents = 3
publishedAt       = ...
isFinal           = false
```

Readers know it only reflects the data received so far and **must not substitute for official figures** if financial reporting requires all 20 units and zero missing transactions. Never label something FINAL just because the UI wants to display a number instead of an empty cell.

## 5. Conditions for Publishing Batch Results

Finite batches usually have a well-defined scope: a list of files, days, a source snapshot, or a set of partitions/offsets.

Suppose day D's report requires 20 files from 4 sources:

```text
EXPECTED INPUT:
  source A: 8 files
  source B: 6 files
  source C: 4 files
  source D: 2 files
TOTAL: 20 required work units
```

Gate conditions:

1. **Input scope is pinned:** immutable input names, versions, fingerprints, and file/partition set for the run.
2. **All required units have committed:** excluding tasks that only started or finished in RAM.
3. **No unrecovered STOP/FAILED units** within the FINAL scope.
4. **Consistent schema and reference versions:** one worker must not join an old mapping while another uses a new mapping.
5. **Output has complete result keys:** day, category, currency, logicVersion; do not add USD and VND together.
6. **Reconciliation succeeds:** count, sum, uniqueness, join cardinality, checksums, and quality rules.
7. **Quarantine/skip complies with contract:** invalid records must not silently disappear.
8. **Output is durably written:** all staging objects/rows are actually ready, not just a succeeded Future on the client.
9. **Atomic publish per protocol:** a single operation switches the active snapshot, preventing consumers from seeing 9/10 new files.
10. **Appropriate access and retention:** do not publish sensitive data to unauthorized consumers.

If a condition fails, the policy may be **BLOCK publication**, continue supplemental processing, or publish **PROVISIONAL** under a separate contract; never bypass gates just to "meet the SLA".

### When a Source Arrives Late

Suppose 19/20 files are processed and the last file is delayed:

- If the dashboard **allows provisional**, you may publish PROVISIONAL with `completed=19/20` and a warning.
- If the summary table serves **official settlement**, you must retain the previous FINAL version or withhold publication for day D.
- If a source is delayed by an incident, the system processing without exceptions does **not** turn missing data into complete data.

## 6. Staging and a Publication Pointer: Preventing Partial Data Visibility

Common pattern:

```mermaid
flowchart LR
    A[Input snapshot] --> B[Workers: normalize / join / aggregate]
    B --> C[Staging data for run R]
    C --> D[Validate + reconcile R]
    D -->|PASS| E[Atomic publish pointer]
    D -->|FAIL| F[BLOCK / fix and rerun]
    E --> G[Published view / API]
    G --> H[Dashboard, downstream]
    I[Old immutable snapshot] -.-> E
```

Instead of writing directly into the rows consumers are reading, each run creates an **immutable snapshot**:

```text
staging/daily-sales/2026-11-29/run-41/
  part-000.parquet
  part-001.parquet
  ...
  manifest.json

staging/daily-sales/2026-11-29/run-42/
  part-000.parquet
  part-001.parquet
  ...
  manifest.json
```

The `manifest` can contain the file list, sizes, checksums, schemaVersion, sourceSnapshot, logicVersion, and record count. Only after all components are verified does a **publication pointer** (or table snapshot metadata) switch from `run-41` to `run-42`.

### 6.1. Why Not Publish by Overwriting In Place?

If 10 data files are overwritten one by one:

```text
10:00 Consumer sees new files #1, #2 + old files #3..#10
10:01 Worker finishes writing #3, #4
10:02 Worker crashes
```

The consumer has read a **mixed-version dataset** where no valid total may have ever existed. An immutable snapshot and an atomically updated pointer solve this problem **if consumers read via the pointer and the referenced snapshot contains all files**.

### 6.2. Object Storage Does Not Guarantee Multi-File Atomic Rename by Default

Do not rely on the assumption that renaming a **directory** is atomic on every object store. Many object storages use key-based namespaces; rename may be implemented as copy/delete, **not** a multi-object transaction.

To achieve snapshot visibility:

1. Write files under a run-specific key, without overwriting the active snapshot.
2. Wait for uploads to succeed and verify the manifest/checksums per protocol.
3. Write the final manifest or durable commit marker.
4. Update the pointer/snapshot catalog using a **compare-and-swap/transaction** operation actually supported by the storage or catalog.
5. Consumers follow only the pointer to the **committed manifest**.
6. Clean up old staging via retention/GC only after ensuring no active readers or recovery processes still need it.

If the system uses a table format with a transaction log and snapshot commit (for example, a table format supporting snapshots), follow the format's and connector's exact protocol. Creating a standalone `_SUCCESS` file does not guarantee atomicity across all operations if consumers do not obey rules and there is no clear commit protocol.

## 7. SQL: Publication Pointer in the Same Transactional Database

PostgreSQL example for a summary report by day, currency, and category. Each `run_id` has its own dataset. Consumers do not read the staging table directly and must filter via `published_outputs`.

### 7.1. Illustrative Schema

```sql
CREATE TABLE output_runs (
    run_id           TEXT PRIMARY KEY,
    dataset_id       TEXT NOT NULL,
    business_day     DATE NOT NULL,
    revision         BIGINT NOT NULL CHECK (revision > 0),
    run_status       TEXT NOT NULL CHECK (
        run_status IN ('STAGING','VALIDATED','BLOCKED')
    ),
    expected_units   BIGINT NOT NULL CHECK (expected_units > 0),
    completed_units  BIGINT NOT NULL CHECK (completed_units >= 0),
    open_quarantine  BIGINT NOT NULL CHECK (open_quarantine >= 0),
    quality_passed   BOOLEAN NOT NULL,
    reconciled       BOOLEAN NOT NULL,
    logic_version    TEXT NOT NULL,
    source_snapshot  TEXT NOT NULL,
    UNIQUE (dataset_id, business_day, revision)
);

CREATE TABLE output_rows (
    run_id         TEXT NOT NULL REFERENCES output_runs(run_id),
    currency       TEXT NOT NULL,
    category       TEXT NOT NULL,
    event_count    BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents    BIGINT NOT NULL,
    PRIMARY KEY (run_id, currency, category)
);

CREATE TABLE published_outputs (
    dataset_id      TEXT NOT NULL,
    business_day    DATE NOT NULL,
    active_run_id   TEXT NOT NULL REFERENCES output_runs(run_id),
    revision        BIGINT NOT NULL CHECK (revision > 0),
    visibility      TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    ),
    published_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (dataset_id, business_day)
);
```

**Mandatory invariant at the service/DB layer:** `active_run_id` must have the same `dataset_id`, `business_day`, and `revision` as the `output_runs` row, and point to a validated run meeting the conditions for `visibility`. A single-column foreign key on `run_id` **does not automatically enforce** these three linked attributes; production deployments can strengthen this with composite foreign keys, constraints/triggers, and controlled publish stored procedures.

### 7.2. Checked Transactional Publish Flow

```text
BEGIN TRANSACTION
  (1) Lock or use optimistic concurrency for the publication key.
  (2) Lock run metadata; verify matching dataset/day/revision.
  (3) Verify run_status=VALIDATED; output rows immutable.
  (4) For FINAL: completed_units=expected_units,
      quality_passed=true, reconciled=true,
      open_quarantine satisfies error policy.
  (5) Verify new revision > active revision,
      or exact retry with same run_id and same revision.
  (6) UPSERT published_outputs pointing to the new run.
COMMIT
```

**Do not modify or add rows to an already published run.** If a producer can continue mutating `output_rows` of that run, the publication pointer does not prevent readers from seeing a changing snapshot. Enforce this using DB permissions, stored procedures, write-once run IDs, or a state protocol enforced at the data layer.

An example pointer upsert **after all gates have been verified within the transaction**:

```sql
INSERT INTO published_outputs (
    dataset_id, business_day, active_run_id, revision, visibility
)
VALUES (
    'daily-sales', DATE '2026-11-29',
    'sales-20261129-run-42', 42, 'FINAL'
)
ON CONFLICT (dataset_id, business_day)
DO UPDATE SET
    active_run_id = EXCLUDED.active_run_id,
    revision      = EXCLUDED.revision,
    visibility    = EXCLUDED.visibility,
    published_at  = now()
WHERE published_outputs.revision < EXCLUDED.revision;
```

This is the **pointer update snippet**, **not** the entire safe publish procedure on its own. You must check metadata/quality gates and handle the `0 rows affected` case: it could be a same-revision retry, a rejected stale revision, or changed data. The transaction needs sufficient locking/conditions so two publishers cannot both act on stale gate results.

### 7.3. Readers See Only the Active Snapshot

A single query:

```sql
SELECT
    p.dataset_id,
    p.business_day,
    p.revision,
    p.visibility,
    r.currency,
    r.category,
    r.event_count,
    r.total_cents
FROM published_outputs AS p
JOIN output_rows AS r
  ON r.run_id = p.active_run_id
WHERE p.dataset_id = 'daily-sales'
  AND p.business_day = DATE '2026-11-29';
```

In PostgreSQL, a single `SELECT` statement under `READ COMMITTED` isolation sees a consistent snapshot of **that statement**: it does not read rows from an uncommitted transaction. If a consumer executes **multiple statements** that need the same revision, run them inside a transaction with an isolation level such as `REPEATABLE READ`, or read `active_run_id` once and pin that immutable snapshot across all related reads. Different databases handle MVCC/isolation differently, so verify against your specific DBMS.

**READ COMMITTED does not mean the data is business-complete**: it only describes transaction visibility. A run with 10/20 units can still commit rows; the publication gate decides whether it qualifies to be called FINAL.

### 7.4. Retention and Readers Still Using an Old Snapshot

When the pointer switches from run-41 to run-42, a reader may have pinned run-41 and still be reading it. Deleting run-41 immediately can cause reader errors or missing reads depending on storage. You need a **snapshot retention/lease/GC policy**: keep old versions at least until no valid readers remain or the published read/recovery window expires.

## 8. Atomic Visibility Does Not Mean Exactly-Once

Suppose a worker reprocesses E-204 and adds 1,200 cents twice into staging; then it publishes the entire snapshot with a flawless pointer transaction. Consumers **do not see partial results**, yet the total is still wrong due to the duplicate event. Conversely, deduplicating every input correctly does not stop consumers from reading a summary table when only 70% of the output has been written.

| Property | What Does It Protect? | What Does It Not Automatically Protect? |
|---|---|---|
| **Atomic publication** | Readers switch cleanly between snapshots, never seeing half a release | Whether snapshot contents are business-correct |
| **Exactly-once effect** | Each valid event produces one effect within the defined scope | Whether the snapshot covers all required sources |
| **Transaction isolation** | Readers/workers observe state per transactional rules | Validation, currency, join fanout |
| **Publish idempotency** | Retrying a publish command does not create unexpected revisions/effects | Whether staging data is complete and correct |
| **Quality gate** | Only versions passing verification are published | Whether readers actually obey the publication pointer |
| **Authorization** | Only authorized principals can view output | Whether results are committed or verified |

A reliable architecture must **combine** these properties within their scopes, rather than picking an "exactly-once" label as a substitute for visibility design.

## 9. Streaming: Early, On-Time, and Final Results

In streaming, windows update continuously. Consider an illustrative contract:

```text
Window W0 = [10:00, 10:05) UTC
Watermark emits ON_TIME when >= 10:05
Window allowed lateness = 2 minutes after end
FINAL when watermark >= 10:07
```

Suppose:

```text
10:04:20  EARLY       count=1, total=100
10:05:00  ON_TIME     count=2, total=300
10:06:00  UPSERT      count=3, total=350
10:07:00  FINAL       count=3, total=350
```

These are **four versioned publications of the same window key**, not four revenue amounts to sum together. You can choose not to emit EARLY, or to emit FINAL only, depending on SLAs and the consumer contract.

### 9.1. Distinguishing EARLY / ON_TIME / FINAL

| Emission Type | Model Timing | What Meaning Is Displayed? |
|---|---|---|
| **EARLY** | Triggered before `windowEnd` | Estimate/provisional; missing events that have not arrived |
| **ON_TIME** | Watermark reaches end boundary per contract | Event-time boundary reached; may still receive late data |
| **LATE UPDATE** | Valid event arrives after ON_TIME but before FINAL | Correction to provisional result; requires upsert/retraction |
| **FINAL** | Configured window-closing threshold reached | Final version under the current acceptance policy |
| **REVISION after FINAL** | Approved historical correction/backfill | New final version; never silently overwrite |

Do not equate `ON_TIME` with "every event that actually occurred has been received". Watermarks are a mechanism for estimating/asserting event-time progress based on sources and configuration, not absolute proof that every device in the world has transmitted its data.

### 9.2. Allowed Lateness Boundary

Under the illustrative model `FINAL when watermark >= end + 2 minutes`:

| Watermark | W0 Publish/Update Eligibility |
|---|---|
| `10:04:59.999` | EARLY may emit per trigger; not yet ON_TIME |
| `10:05:00.000` | Reaches ON_TIME boundary |
| `10:06:59.999` | May update due to accepted late events |
| `10:07:00.000` | FINAL; clean up W0 state per contract |
| `10:07:00.001` | New W0 events go to a separate TOO_LATE/correction path |

This is **the lesson's definition**, not a default across all frameworks. Some engines use timer triggers, different inclusive/exclusive bounds, or do not emit a separate FINAL update. Always write tests against the contract of the engine/connector you deploy.

### 9.3. Multiple Partitions and Watermarks

One source partition has watermark 10:20 while another has only reached 10:03. If the result requires totals from both and the engine uses the minimum relevant progress, you cannot finalize W0 based solely on the fast partition.

An idle partition may be excluded from watermark holding **according to engine rules**, but marking a partition idle incorrectly can drop late data prematurely. When state is incomplete, "advancing the watermark to get reports out faster" breaks the time contract rather than optimizing publication.

### 9.4. Should Empty Windows Display Zero?

Having no records in a window can lead to:

- Emitting no row for that window.
- Emitting `count=0,total=0` if the contract requires every time bucket.
- Keeping `NO_DATA` / `SOURCE_MISSING` when the source is actually incomplete.

**Zero and missing data are not equivalent.** Generate zero buckets only when you know the source scope is complete per contract; do not infer zero from having received no messages on a disconnected partition.

## 10. Output Keys, Revisions, and Consumer Behavior

An aggregate should have a stable identity:

```text
publicationKey =
  (datasetId, logicVersion, groupKey, windowStart, windowEnd)

revision = 1, 2, 3...
visibility = PROVISIONAL / FINAL
```

For daily reports instead of hourly windows, you can replace `(windowStart,windowEnd)` with `businessDay` and the business timezone. Include `currency` in `groupKey` if multiple currencies exist.

### 10.1. Append, Upsert, and Retraction

| Output Mode | Meaning | What Must the Consumer Do? |
|---|---|---|
| **Append-only facts** | Each row is an independent fact | Can sum by fact ID after dedup |
| **Upsert full value** | New row replaces the **full value** of the same output key | Keep latest revision; **do not sum revisions** |
| **Delta/changelog** | Row is a +/- change to a value | Apply each delta exactly once by sequence/transaction |
| **Retract + insert** | Withdraw old version then write replacement | Must consume both effects under commit protocol |
| **Snapshot publication** | Pointer references an immutable set of rows | Read entire snapshot for one pinned revision |

**Do not mix semantics.** If the sink emits `ON_TIME total=300` then `UPSERT total=350`, a consumer that appends and SUMs will report `650` instead of `350`. If the sink emits `DELTA +50`, a consumer that overwrites with 50 is also wrong.

### 10.2. Revisions Arriving Out of Order

Due to retries/network delays, `revision=5` can arrive before `revision=4`. With full-value upsert:

```text
Accept(candidate) when:
  candidate.revision > stored.revision

Equal revision:
  treat as retry only if same identity and same content;
  if different, report conflict.

Lower revision:
  ignore/reject per contract; do not overwrite newer value.
```

Revision numbers must belong to **a sequence with a clear owner/synchronizer**. If multiple producers independently generate `revision=5` for different contents, comparing revision numbers alone is insufficient; you need compare-and-swap/fencing and checks on identity, hash, or commit token.

### 10.3. Consumers Must Not Silently Change Scope

If a user requests **FINAL only**, the consumer must not display PROVISIONAL just because FINAL is not ready yet. If the system allows a "Live" dashboard, it must label it as provisional, show source scope, and display update time. UI status must also reflect when data is stale or revoked.

## 11. Publication via Brokers and APIs

### 11.1. Output Topics Do Not Automatically Give All Consumers Simultaneous Visibility

A system may write multiple output messages for one snapshot. A topic consumer can receive **a subset of messages** before receiving all of them and continue processing. For atomic visibility, you may need:

- Broker transactions / transactional batches matching consumer isolation;
- Or a **manifest/commit marker** pointing to the ready set of records;
- Or keyed outputs with revisions where consumers wait for FINAL status;
- Or a sink/table snapshot that consumers query consistently.

Kafka transactions can provide atomic visibility of transactional records and offsets within Kafka's scope when using the proper APIs, transactions, and `read_committed`. That **does not automatically make an HTTP call, an object store file, or an external database commit atomically together**.

### 11.2. Which Version Should an API Return?

A reporting REST API can include metadata:

```json
{
  "datasetId": "daily-sales",
  "businessDay": "2026-11-29",
  "revision": 3,
  "visibility": "FINAL",
  "sourceScope": "snapshot-042",
  "complete": true,
  "publishedAt": "2026-11-29T10:15:00Z",
  "results": [
    {"currency": "USD", "category": "PHONE", "totalCents": 1400}
  ]
}
```

This is an illustrative payload, not real financial data. The API must define cache policy/ETags and behavior when the revision changes. Stale caches can cause two users to see different revisions; that is a separate **propagation/caching lag**, not necessarily a publisher transaction bug.

### 11.3. When There Are Multiple Sinks

If the same result must reach a database and trigger a webhook:

```text
DB COMMIT succeeded
Webhook timed out
```

You cannot claim "both places published atomically" without a cross-system transaction/commit protocol. You can:

- Publish in the database first and write an **outbox event** in the same transaction;
- Relay the outbox to the webhook/broker with an idempotency key;
- Have consumers handle duplicates while tracking webhook delivery state separately;
- Or use a coordinator/transaction if the systems support a suitable protocol.

**Publication in the DB** and **notification to subscribers** are two different boundaries. A sent webhook does not mean all consumers received/ACKed it; nor can you roll back an already sent email just because the DB switched pointers.

## 12. Java 17: Publishing Immutable Snapshots Under a Quality Gate

The following example builds a small in-RAM pipeline:

1. Java Stream API aggregates events into `Map<GroupKey,Stats>`.
2. A `Candidate` describes a run awaiting publication: version, unit counts, quality, and durability **assumed by the model**.
3. `Publisher` validates the contract and updates **an `AtomicReference<Snapshot>`**.
4. Readers fetch only the published snapshot, never reading candidate data under construction.
5. Retrying the same revision and content is idempotent; older revisions cannot overwrite; a new FINAL must use a new revision if corrected.

**This is an in-memory illustration of visibility and versioning, not durable multi-JVM publication.** In production, replace `AtomicReference` with a database transaction, table snapshot, or manifest protocol providing the required atomicity and recovery.

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;

public class VersionedPublicationDemo {
    record Sale(String currency, String category, long cents) {}
    record GroupKey(String currency, String category) {}

    record Stats(long count, long totalCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(totalCents, other.totalCents()));
        }
    }

    enum Visibility { PROVISIONAL, FINAL }

    record Candidate(
            String runId,
            long revision,
            Visibility visibility,
            int expectedUnits,
            int completedUnits,
            int openQuarantine,
            int allowedOpenQuarantine,
            boolean schemaCompatible,
            boolean qualityPassed,
            boolean reconciled,
            boolean durableOutputReady,
            Map<GroupKey, Stats> results
    ) {
        Candidate {
            results = Map.copyOf(Objects.requireNonNull(results));
        }
    }

    record Snapshot(
            String runId,
            long revision,
            Visibility visibility,
            int completedUnits,
            int expectedUnits,
            Map<GroupKey, Stats> results
    ) {
        Snapshot {
            results = Map.copyOf(results);
        }
    }

    static Map<GroupKey, Stats> aggregate(List<Sale> sales) {
        // Collector builds partial results and merges, avoiding
        // concurrent mutation of a shared HashMap across workers.
        return sales.stream().collect(Collectors.groupingBy(
                s -> new GroupKey(s.currency(), s.category()),
                Collectors.reducing(
                        new Stats(0L, 0L),
                        s -> new Stats(1L, s.cents()),
                        Stats::plus
                )
        ));
    }

    static final class Publisher {
        private final AtomicReference<Snapshot> active =
                new AtomicReference<>();

        Snapshot visible() {
            // Readers obtain a complete immutable snapshot
            // within the scope of one JVM.
            return active.get();
        }

        private static void validate(Candidate candidate) {
            Objects.requireNonNull(candidate, "candidate");
            Objects.requireNonNull(
                    candidate.visibility(), "visibility");
            if (candidate.runId() == null
                    || candidate.runId().isBlank()
                    || candidate.revision() <= 0
                    || candidate.expectedUnits() <= 0
                    || candidate.completedUnits() < 0
                    || candidate.completedUnits()
                        > candidate.expectedUnits()
                    || candidate.openQuarantine() < 0
                    || candidate.allowedOpenQuarantine() < 0) {
                throw new IllegalArgumentException(
                        "Invalid publication metadata");
            }
            if (!candidate.durableOutputReady()
                    || !candidate.schemaCompatible()
                    || !candidate.qualityPassed()
                    || candidate.openQuarantine()
                        > candidate.allowedOpenQuarantine()) {
                throw new IllegalStateException(
                        "Staging not ready or quality gate FAILED");
            }
            if (candidate.visibility() == Visibility.FINAL
                    && (candidate.completedUnits()
                            != candidate.expectedUnits()
                        || !candidate.reconciled())) {
                throw new IllegalStateException(
                        "FINAL requires completeness and reconciliation PASS");
            }
            for (var entry : candidate.results().entrySet()) {
                GroupKey key = Objects.requireNonNull(entry.getKey());
                Stats stats = Objects.requireNonNull(entry.getValue());
                if (key.currency() == null
                        || key.currency().isBlank()
                        || key.category() == null
                        || key.category().isBlank()
                        || stats.count() < 0) {
                    throw new IllegalArgumentException(
                            "Invalid Group/Stats");
                }
            }
        }

        Snapshot publish(Candidate candidate) {
            validate(candidate);
            Snapshot proposal = new Snapshot(
                    candidate.runId(),
                    candidate.revision(),
                    candidate.visibility(),
                    candidate.completedUnits(),
                    candidate.expectedUnits(),
                    candidate.results());

            while (true) {
                Snapshot old = active.get();
                if (old != null) {
                    if (proposal.revision() < old.revision()) {
                        throw new IllegalStateException(
                                "Cannot overwrite with older revision");
                    }
                    if (proposal.revision() == old.revision()) {
                        if (proposal.equals(old)) {
                            return old; // Retry with identical effect.
                        }
                        throw new IllegalStateException(
                                "Duplicate revision with different content");
                    }
                    if (old.visibility() == Visibility.FINAL
                            && proposal.visibility()
                                != Visibility.FINAL) {
                        throw new IllegalStateException(
                                "Correction after FINAL must be a new FINAL");
                    }
                }

                if (active.compareAndSet(old, proposal)) {
                    return proposal;
                }
                // Another publisher just published; re-check revision.
            }
        }
    }

    static Candidate candidate(
            String run,
            long revision,
            Visibility visibility,
            int expected,
            int completed,
            boolean reconciled,
            Map<GroupKey, Stats> results
    ) {
        return new Candidate(
                run, revision, visibility, expected, completed,
                0, 0,          // Allow zero open quarantine.
                true, true,    // Schema and quality already PASS.
                reconciled,
                true,          // Simulate staging already durable.
                results);
    }

    static void show(String label, Snapshot snapshot) {
        System.out.println(label + " revision="
                + snapshot.revision()
                + " visibility=" + snapshot.visibility()
                + " units=" + snapshot.completedUnits()
                + "/" + snapshot.expectedUnits());
    }

    public static void main(String[] args) {
        Publisher publisher = new Publisher();
        GroupKey phone = new GroupKey("USD", "PHONE");
        GroupKey laptop = new GroupKey("USD", "LAPTOP");

        Map<GroupKey, Stats> partial = aggregate(List.of(
                new Sale("USD", "PHONE", 100)
        ));

        Snapshot v1 = publisher.publish(candidate(
                "sales-r1", 1L, Visibility.PROVISIONAL,
                2, 1, false, partial));
        show("published", v1);

        // Incomplete run must not be promoted to FINAL.
        try {
            publisher.publish(candidate(
                    "invalid-final", 2L, Visibility.FINAL,
                    2, 1, false, partial));
            throw new AssertionError("Must block incomplete FINAL");
        } catch (IllegalStateException expected) {
            System.out.println("blocked incomplete FINAL");
        }
        show("still-visible", publisher.visible());

        Map<GroupKey, Stats> complete = aggregate(List.of(
                new Sale("USD", "PHONE", 1200),
                new Sale("USD", "LAPTOP", 2500)
        ));
        Snapshot v2 = publisher.publish(candidate(
                "sales-r2", 2L, Visibility.FINAL,
                2, 2, true, complete));
        show("published", v2);

        // Same candidate is an idempotent retry.
        if (publisher.publish(candidate(
                "sales-r2", 2L, Visibility.FINAL,
                2, 2, true, complete)) != v2) {
            throw new AssertionError("Retry must preserve snapshot");
        }

        // Verified correction -> new FINAL revision.
        Map<GroupKey, Stats> corrected = aggregate(List.of(
                new Sale("USD", "PHONE", 1100),
                new Sale("USD", "LAPTOP", 2500)
        ));
        Snapshot v3 = publisher.publish(candidate(
                "sales-r3", 3L, Visibility.FINAL,
                2, 2, true, corrected));
        show("published", v3);
        System.out.println("current-phone-cents="
                + publisher.visible().results().get(phone).totalCents());
        System.out.println("current-laptop-cents="
                + publisher.visible().results().get(laptop).totalCents());
        System.out.println("old-v2-phone-cents="
                + v2.results().get(phone).totalCents());
    }
}
```

Expected output:

```text
published revision=1 visibility=PROVISIONAL units=1/2
blocked incomplete FINAL
still-visible revision=1 visibility=PROVISIONAL units=1/2
published revision=2 visibility=FINAL units=2/2
published revision=3 visibility=FINAL units=2/2
current-phone-cents=1100
current-laptop-cents=2500
old-v2-phone-cents=1200
```

In the example, revision 2's result remains stored in `v2` and is not mutated when revision 3 arrives. New readers receive revision 3 via `AtomicReference`, while readers that already fetched `v2` continue seeing v2's immutable data. Input transformations use the Stream API; the publisher **never** mutates the maps workers passed into candidates.

### 12.1. What Is Guaranteed by the Code?

- A single `active.get()` returns **one snapshot reference**, never two maps from two revisions.
- `Map.copyOf` and immutable records prevent modifying maps through the published API, provided keys/values are also immutable like the demo records.
- `compareAndSet` prevents two publishers in the **same JVM** from blindly overwriting each other; older revisions are rejected after a newer revision wins.
- FINAL cannot be published if units are missing or reconciliation has not passed.
- Retrying the exact same candidate does not create a new revision.
- PROVISIONAL can be published with incomplete units **because the example contract allows provisional data**; it cannot masquerade as FINAL.

### 12.2. What the Code Does **Not** Guarantee

1. `AtomicReference` exists only in the RAM of **one JVM**; a crash loses the pointer without a durable store. It does not coordinate across machines.
2. `durableOutputReady=true` is only a simulated flag. Production requires **real commit/staging manifest proof**, never trusting a worker-reported boolean.
3. The demo lacks reader authorization, retention, API caching, schema versions, reference snapshots, or lease/generation fencing.
4. `qualityPassed` and `reconciled` are simulated flags without real checks running. Separate an authorized validator, verification outputs, and audit records.
5. `revision` must be allocated exclusively per output key; the demo has no database sequence/transaction/fencing across instances.
6. There is no real dedup, checkpointing, external sink, Kafka transaction, late event, or retraction. These require dedicated designs when sources retry or outputs stream.
7. `Map.copyOf` does not deep-clone arbitrary objects; the demo uses immutable records so it suffices. If values are mutable lists/maps, deep-freeze or serialize snapshots.
8. The illustrative correction `1200 -> 1100` **replaces a verified total**, without modeling record reversals or a ledger. In real business domains, reconcile against the source and record the correction reason.
9. If snapshots are huge, keeping multiple `Map`s in RAM increases memory pressure; production uses immutable storage and appropriate retention/GC.
10. All "safety" guarantees depend on **consumers reading through the publisher**, never bypassing it to read mutable build state.

## 13. Publication Gate and Quality Gate Are Two Separate Layers

A record can be processed correctly while the snapshot is still incomplete for publication. Conversely, having all files present does not prove the join/aggregate logic is right.

### 13.1. Data Quality Verification

| Check | Example | When It FAILS |
|---|---|---|
| Schema | All records match supported schema | STOP or quarantine per policy |
| Unique identity | Each valid event contributes once | Block FINAL, fix dedup |
| Join cardinality | `productId` unique if contract requires | Block publishing totals with wrong fanout |
| Currency/units | Do not add USD and VND | Block or split groups / apply rate conversion |
| Sum/count reconciliation | Sum across categories equals valid source total | Investigate discrepancy |
| Source completeness | All required units/partitions/offset prefixes present | Keep provisional/blocked |
| Reference version | Same mapping/FX rate snapshot | Rebuild against consistent snapshot |
| Quarantine budget | Record count and impacted value within threshold | Block FINAL or publish approved incomplete |
| Late data policy | Watermark/allowed lateness respected | Do not finalize prematurely |
| Commit proof | All output parts durably written | Do not switch pointer yet |

Choose checks according to business requirements. For reports requiring every transaction, `openQuarantine > 0` may **forbid FINAL**. For telemetry dashboards allowing sampling, an approved missing rate may be acceptable; however, **you must publish the completeness level and error bounds**, never using misleading status labels.

### 13.2. Technical Publication Verification

- Candidate snapshot was not modified after validation.
- All files/rows referenced by the manifest are committed.
- Revision and `sourceSnapshot` match the validated candidate.
- Pointer update is atomic within the storage/catalog guarantees.
- New readers can open the complete snapshot by revision.
- Old readers do not have in-use data deleted out from under them.
- Retrying publish with the same run ID does not spawn an unexpected active snapshot.

**Both layers must PASS:** accurate data published halfway is dangerous; atomic publication of inaccurate data is equally dangerous.

## 14. Publication for Outputs with Adjustments/Corrections

A system may need to emit a correction for a day that was already FINAL due to refunds, FX rate fixes, or CDC backfills.

Sample flow:

```text
published FINAL revision=5
    -> receive correction with valid eventId/revision
    -> build candidate revision=6 from source of truth
    -> reconcile both the delta and the final total
    -> write staging revision=6
    -> publish pointer revision=6
    -> revision=5 remains queryable as-of per retention
```

Do not simply take the old FINAL and add the correction without knowing whether it is:

- A new event to add;
- An event replacing an old value, requiring **subtract old, add new**;
- A deleted record, requiring **retraction**;
- A reference mapping change, which may shift categories;
- A new version of the source snapshot, requiring recomputation.

### 14.1. When Should Corrections Appear?

If a correction has committed to staging but validation has not passed, the dashboard continues viewing revision 5. Once revision 6 passes the gate, the pointer switches to 6. If the system needs to show a **pending correction**, separate a distinct status/label instead of mutating FINAL numbers without a trace.

### 14.2. Preserving Provenance

Each publication should carry:

```text
publicationId
runId
revision
sourceSnapshot/version
logicVersion/referenceVersion
qualityReport/checksum
publishedAt
supersedesPublicationId
correctionReason / approver (if needed)
```

Not all metadata must appear in the primary UI; however, enough must be retained to query history, reconcile, and explain numbers at any point in time.

## 15. Publication in Distributed Systems

A system with 20 reducers can finish writing outputs one by one:

```text
Reducer 0 .. 18: COMMITTED
Reducer 19: FAILED
```

If publication is triggered by `18 workers finished` or `output files appeared`, consumers may observe a table missing a partition.

### 15.1. Partition/Attempt Manifests

A run needs an **expected partition set**:

```text
Expected = {P0, P1, ..., P19}
Committed = {P0, P1, ..., P18}

ReadyForFinal = (Committed == Expected)
             AND qualityPassed
             AND reconciliationPassed
             AND durableOutputsVerified
```

A partition can be retried and produce multiple attempts. Only **one committed attempt** is accepted per protocol—never combine outputs from both old and new attempts. The manifest must track partition ID, attempt token, checksum/row count, and appropriate versions.

### 15.2. Stale Worker Returning After a Rescale

If worker A held lease generation 7, and worker B in generation 8 completed the new snapshot, A must not republish an old snapshot after B commits. You need **fencing tokens**, compare-and-swap transactions, or generation checks at the publication pointer store; a `done` file from A is not sufficient proof.

### 15.3. Backpressure Is Not a Reason to Publish Early

When the sink is slow, marking a run `FINAL` before all parts finish writing just to "free RAM" is wrong. Instead:

- Bound queues and in-flight bytes, applying backpressure to mappers/reducers;
- Bound write/commit concurrency to sink capacity;
- Spill or write durable staging within quotas;
- Preserve source replay positions without early ACKs;
- Publish when gates are met, not when queues grow long.

A streaming pipeline whose watermark stalls due to a slow partition must likewise never unilaterally mark FINAL to evict state in violation of its late-data policy.

## 16. Consumer Isolation, Caching, and Consistency

Even when the publisher works properly, **what readers experience** still depends on how consumers fetch data.

| Scenario | Risk | Mitigation |
|---|---|---|
| Querying staging directly | Seeing partial/unverified rows | Grant access only to the published view |
| One page calling 5 independent APIs | Each API receives a different revision | Pin revision/snapshot token across the whole page |
| Reading pointer then reading data in two transactions | Pointer may change between reads | Use a pinned immutable snapshot or appropriate transaction isolation |
| Caching by URL without revision | Serving stale results after publication | ETag/revision-aware cache & invalidation |
| Report requiring FINAL only | Accidentally reading PROVISIONAL | Filter per visibility contract |
| CDC emitting changed rows across transactions | Consumers observe partial updates | Use transaction markers / atomic snapshot publication |
| Long-running reader when GC deletes old snapshot | Missing files/rows | Proper retention/reader lease/GC |
| Offline consumer receiving late notification | Applying an older revision | Check current revision before applying |

### 16.1. What Does "Simultaneous Visibility" Mean?

In distributed systems, it is hard to promise every client/cache worldwide sees the same revision **instantaneously**. Contracts should typically specify:

- **Atomic snapshot:** every valid read sees a consistent version.
- **Read-your-publish** (if needed): publisher or owner can read the revision just committed.
- **Freshness SLA:** caches/consumers observe the new revision within a measured bound.
- **As-of query:** consumers can request a specific snapshot.

These are distinct properties. An atomic database publication pointer does not automatically invalidate frontend caches immediately; a slow-updating cache does not necessarily mean reads are torn across revisions.

## 17. Failures and Crash Points to Test

### 17.1. Fault Injection Matrix

| Failure Point | Expected Behavior |
|---|---|
| Worker crashes after writing partial staging | Active pointer **does not change** |
| One part upload succeeds, another fails | Candidate fails the FINAL gate |
| Validator FAILS after output is written | Failed run is not published |
| Crash after VALIDATED before pointer update | Readers continue seeing previous snapshot |
| Pointer update transaction rolls back | Readers continue seeing previous snapshot |
| Pointer commit succeeds but client loses ACK | Retry checks run/revision, does not overwrite backward |
| Two concurrent publishers push two revisions | Only one valid monotonic revision chain; CAS/fencing enforced |
| Old worker tries to publish after lease expiry | Rejected by generation/attempt |
| Reader pinning old snapshot when pointer switches | Reader can complete on the old snapshot |
| Garbage collector deletes snapshot being read | **Test must detect and prevent this** |
| Quarantine exceeds budget before FINAL | FINAL blocked per contract |
| One source partition incomplete | Snapshot not published as FULL/FINAL |
| Watermark below FINAL threshold | Window FINAL not emitted |
| Late update/revision arrives out of order | Newer version not overwritten by older version |
| Sink API times out after accepting publication | Recover via idempotency key, do not re-invoke blindly |
| Outbox relay sends duplicate notifications | Consumer deduplicates / checks revision |
| Output missing currency/key | Quality gate fails or handled per policy |
| Wrong join fanout despite plausible record counts | Reconcile by key/join pairs to block |

### 17.2. Property Tests for Publication

**Invariant A — No half-published state**

```text
Every public read:
  snapshot == S_old
      OR
  snapshot == S_new

Must never be an arbitrary mix of S_old and S_new.
```

**Invariant B — Monotonic revisions**

```text
currentRevision never decreases.
retry with same revision + content -> idempotent.
same revision + different content -> conflict.
```

**Invariant C — Gate before FINAL**

```text
FINAL => allRequiredUnitsCommitted
      AND schema/referenceCompatible
      AND qualityGatePassed
      AND reconciliationPassed
      AND durableOutputReady
      AND publicationCommitSucceeded
```

**Invariant D — Reconcilable**

```text
published output by key/currency/window
  == baseline from valid source set,
     after dedup, join, correction, and late policy.
```

When PROVISIONAL data exists, the baseline must use the **provisionally completed source scope**, not compare a provisional snapshot against the full final input as if the two scopes were identical.

## 18. Testing Concurrent Read Paths

A single-threaded test usually fails to catch consumers seeing half-baked state. Design tests where:

1. Reader A opens revision 7 and begins paging through results.
2. Publisher prepares revision 8 in staging, intentionally pausing mid-write.
3. Reader B queries the current snapshot before revision 8 publishes: must still see revision 7.
4. Publisher finishes verification and commits the pointer to revision 8.
5. Reader C starts reading: must see complete revision 8.
6. Reader A continues with its pinned snapshot: must still see revision 7 per retention/isolation.
7. Use fault injection/kill publisher at each point; never allow mixing 7 and 8 within **a contract-protected read session**.

If the system returns pagination tokens, tokens should bind to the revision/snapshot so page 1 of revision 7 and page 2 of revision 8 are not stitched into one report without warning.

### 18.1. Testing Publication Notifications

A "revision 8 available" notification may arrive before caches refresh or after revision 9 has gone live. Consumers should treat notifications as **signals to check the publication catalog**, rather than assuming the notification payload is the latest source of truth.

## 19. Measuring Publication and Visibility Quality

| Metric | What Does It Answer? |
|---|---|
| `runs_staging` / `runs_validated` | How many runs are pending / passed the gate? |
| `publication_success` / `publication_failed` | Did publish commits succeed? |
| `publication_blocked_by_reason` | Blocked due to missing units, quality, schema, or reference? |
| `source_scope_completeness` | How many required inputs have committed? |
| `open_quarantine_count` | Is there data excluded from output? |
| `reconciliation_diff` | Do totals/counts per key diverge from baseline? |
| `publication_revision` | What is the current active version? |
| `publication_lag` | Time from source ready/event end to publication |
| `provisional_to_final_duration` | How long does a window stay provisional? |
| `watermark_lag` / `open_windows` | Can streaming finalize on schedule? |
| `staging_bytes` / `snapshot_retention_bytes` | Storage cost of retaining versions |
| `manifest_checksum_failures` | Do output files match the manifest? |
| `reader_snapshot_conflicts` | Are readers hitting missing data / revision skew? |
| `cache_staleness` | How long do clients see stale versions? |
| `publish_retry_idempotent` | Do retries preserve the active revision? |
| `correction_revision_count` | How many revisions occurred after FINAL? |

Measure timestamps separately:

```text
sourceReadyAt
processingFinishedAt
stagingDurableAt
validationPassedAt
publicationCommittedAt
consumerObservedAt
```

With these milestones, we can distinguish **processing lag**, **quality/reconciliation lag**, **publication commit lag**, and **cache/consumer lag**. Never assume every case of "dashboard updated late" is caused by slow CPU processing.

## 20. Common Mistakes

1. **Equating "written to file/table" with "eligible for publication".** Output may still miss units or fail validation.
2. **Gradually overwriting active files in place.** Readers may observe a mixed snapshot of two revisions.
3. **Assuming directory rename is atomic on every object store.** It may be copy/delete.
4. **Relying on `_SUCCESS` while readers still scan all files directly.** Markers have no effect unless enforced.
5. **Treating READ COMMITTED as business completeness.** Transaction commit and completeness are distinct.
6. **Checking only the count of stopped workers.** A required partition may never have been processed.
7. **Ignoring schema/reference versions.** Two reducers may use different mappings.
8. **Ignoring the quarantine budget and writing FINAL.** Reports may miss critical transactions.
9. **Calling streaming ON_TIME equivalent to FINAL.** Late events can still be accepted per watermark policy.
10. **Advancing watermarks to publish faster.** Valid events may be misclassified as TOO_LATE.
11. **Appending EARLY/ON_TIME/UPSERT/FINAL records and summing them.** Double-counts revisions of the same window.
12. **Omitting revision checks / CAS.** Stale workers can overwrite newer snapshots.
13. **Keeping snapshots immutable in name while letting workers keep inserting rows into a published run.** Defeats the pointer's purpose.
14. **Deleting old snapshots too early.** Readers pinning older versions can fail.
15. **Generating a new publicationId for a retry of the same effect without checking prior transactions.** Leads to duplicate notifications or releases.
16. **Assuming exactly-once automatically yields atomic visibility.** Each event adds once, yet output can be published halfway.
17. **Assuming atomic visibility guarantees correct totals.** Snapshots can still contain duplicates/fanout/wrong currencies.
18. **Failing to label PROVISIONAL clearly.** Consumers treat incomplete numbers as settlement data.
19. **Not pinning revisions across multi-API calls or pagination.** One page stitches rows from two publications.
20. **Treating a broker notification as all consumers seeing the new version.** Caching/isolation/ACKs have their own SLAs.
21. **Not storing provenance on corrections.** Cannot explain previously published figures.
22. **Testing only successful publish paths without testing crashes between staging and commit.** Leaves gaps where readers see partial data.

## 21. Exercises

**Exercise 1 — Publication Boundary.** A batch wrote 19/20 output files, and all 19 passed validation. May the dashboard display this as FINAL? If PROVISIONAL is allowed, what metadata must be present?

**Exercise 2 — Four Timestamps.** An event occurred at 09:59, processed at 10:04, committed at 10:04:02, published at 10:15. Distinguish event time, processing time, commit time, and publication time; which is used for window assignment?

**Exercise 3 — Mixed Snapshot.** A worker sequentially overwrites 10 files of the active report. Upon crashing after file #4, what do readers see? Design a staging and publication pointer alternative.

**Exercise 4 — Object Store.** Why can you not assume renaming a directory on an object store is atomic? List the prerequisites before a snapshot manifest is considered committed.

**Exercise 5 — SQL.** Using the `output_runs/output_rows/published_outputs` schema, write a query retrieving only the active report. Why should consumers not read `output_rows` without joining the publication pointer?

**Exercise 6 — Isolation.** A dashboard runs two queries: the first gets totals by category, the second gets counts. The pointer switches revisions between the two queries. Propose how to pin the snapshot/transaction so both figures match the same revision.

**Exercise 7 — Quality.** A run completes 20/20 units but still has two unparsed revenue records. When can it publish FINAL, when must it BLOCK, or when only PROVISIONAL? Which contract decides?

**Exercise 8 — Schema.** Two workers process the same day, one using `products-v7` and one using `products-v8`. Why can totals be wrong even though both workers reported "SUCCESS"? Propose a version gate.

**Exercise 9 — Java.** Run `VersionedPublicationDemo`. Try publishing revision 2 FINAL when only 1/2 units is complete and verify revision 1 remains visible.

**Exercise 10 — Concurrent Java.** Write a test with two threads publishing revision 3 and revision 4 to the same `Publisher`. After completion, what is the valid state? Why must revision 3 never overwrite 4?

**Exercise 11 — Publish Retry.** After the pointer commits revision 8, the client loses the ACK. The client retries with the same revision and content. Design the idempotent outcome and how to distinguish a retry from a conflicting content change.

**Exercise 12 — Streaming.** Window `[10:00,10:05)` is ON_TIME at watermark 10:05 with 2-minute allowed lateness. Does a W0 event arriving at watermark 10:06:30 update the total? When does it become FINAL under the contract?

**Exercise 13 — Final Boundary.** Check watermarks at exactly 10:06:59.999 and 10:07:00 for W0 in Exercise 12. Why must tests specify `>=` vs `>`?

**Exercise 14 — Multiple Revisions.** A dashboard receives EARLY=100, ON_TIME=300, UPSERT=350, FINAL=350 for the same window. Using full-value upsert, what should be stored at the end? Why is summing to 1,100 wrong?

**Exercise 15 — Out-of-Order Consumer.** Revision 5 arrives before revision 4. Design a compare-and-set/revision gate at the sink so old versions do not overwrite newer ones.

**Exercise 16 — Correction.** A day was already FINAL at revision 7, but a refund arrives the next day. Describe the process to produce revision 8, reconcile, and allow historical queries for revision 7.

**Exercise 17 — Multi-Sink.** The database publishes the snapshot successfully, but the webhook sending the publish event times out. Can you claim both committed atomically? Propose an outbox and idempotent consumer.

**Exercise 18 — Failure Injection.** Inject crashes before/during/after staging writes and before/after pointer commit. At each point, which version should be visible to readers?

**Exercise 19 — Partition.** A job has 20 reducers; the last reducer dies after creating a file but before manifest commit. What attempt ID, checksum, and commit marker must be stored to avoid mistaking retry outputs?

**Exercise 20 — Backpressure.** The sink is congested and queues grow fast. Why must you not flip STAGING to FINAL to free RAM? Design in-flight byte throttling.

**Exercise 21 — Cache.** The publication pointer moved to revision 9, but the CDN still serves revision 8. How does this differ from a reader seeing half revision 8 / half revision 9? Propose ETag/TTL and freshness SLOs.

**Exercise 22 — Zero vs Missing.** A window receives no records from partition B, which is offline. May you display 0 revenue? What evidence is needed to distinguish "no transactions" from "data not yet received"?

**Exercise 23 — Security.** The staging table contains sensitive details, whereas the published view only exposes category totals. Design access controls so consumers cannot bypass the publication gate.

**Exercise 24 — End-to-End Verification.** Write a test plan covering sequential baseline, distributed shuffle, watermark/late events, quarantine, retries, corrections, concurrent readers, and auditing; state invariants by currency/group/window/revision.

### Hint for Exercise 14

With full-value upsert, the milestones:

```text
revision 1 EARLY    total=100
revision 2 ON_TIME  total=300
revision 3 UPSERT   total=350
revision 4 FINAL    total=350

Latest full value = 350
Do not sum the revisions into 1100.
```

### Hint for Exercise 18

```text
Old active snapshot = revision 5
New candidate       = revision 6

Crash before pointer COMMIT:
  -> Revision 5 remains active.

Pointer commit succeeds:
  -> New readers see complete revision 6.

Reader pinning revision 5:
  -> Can still read revision 5 per retention/isolation.
```

## 22. Key Takeaways

**Results are only allowed to become visible when they satisfy the publication contract, not as soon as a worker finishes computing or a sink partially writes.** The contract must specify input scope, logic/reference versions, completeness, quality, reconciliation, PROVISIONAL/FINAL status, durable commit mechanics, and a consistent read protocol.

In **DATA_PROCESSING**, **stage then validate** before switching the **publication pointer/snapshot** atomically. For batch, FINAL requires mandatory units committed and quality gates passed. For streaming, ON_TIME may still receive late events; EARLY/UPSERT/FINAL emissions are **versions of the same result**, not multiple facts to sum. In distributed setups, control attempts, revisions, fencing, manifests, backpressure, and retention. On the consumer side, pin snapshots and respect output semantics (append, upsert, delta, or retraction). Finally, test crashes/replays and concurrent readers: **every valid read must observe an eligible, consistent version—never half-published data or an incomplete report disguised as FINAL**.

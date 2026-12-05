# Reconciling Skipped Items in Spring Batch

> **Chapter:** Skip and Recovery
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and suitable distributed models; learning to measure bottlenecks, ensure thread safety, handle retry/restart, and operate jobs within real resource constraints.

**Skipping helps a batch continue when encountering a skippable faulty record, but it does not by itself prove the final data is correct.** A `COMPLETED` job can still be missing critical records, while a `FAILED` worker may have already committed many earlier results. **Reconciling skipped items** is the process of proving every input item has an explainable business outcome, every faulty item is traceable and replayable, and no data loss or duplicate side effects occurred after retries/restarts.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `readSkipCount`, `processSkipCount`, `writeSkipCount`, `filterCount`, `readCount`, and `writeCount` from the number of **unique business records**.
2. Build reconciliation invariants using **source snapshot + source key + outcome status**, including parse errors where an object was never constructed.
3. Design durable quarantine/audit storage paired with `SkipListener` without producing duplicates on rollback, retry, restart, or concurrent multi-partition execution.
4. Reconcile via SQL across source manifest, business output, and quarantine; detect missing items, conflicting states, business duplicates, and unprocessed items.
5. Aggregate metrics from worker `StepExecution` records without overcounting across multiple `JobExecution` runs or confusing `COMPLETED` status with passing data quality.
6. Establish publish gate criteria, remediation runbooks, and fault-injection tests for local/remote workloads.

## 1. The Real Questions to Answer

Suppose a job imports 10 million orders split into 16 partitions, where each worker has `skipLimit(20)`. After running:

- Some CSV lines fail to parse and are skipped on read.
- Some orders are rejected by `ItemProcessor` for rule violations.
- Some processed records fail individual item writes in the writer.
- Some items are **validly filtered** by the processor—not errors.
- One worker fails and restarts; in a remote environment, a broker may redeliver requests.

Business questions that **cannot** be answered solely by `BatchStatus.COMPLETED`:

| Question | Source of Evidence |
| --- | --- |
| How many records are in the input snapshot? | Immutable source manifest/snapshot |
| Which records produced valid outcomes? | Business output/ledger with source identity |
| Which records were excluded by valid rules? | Traceable filter decisions |
| Which records were skipped in read/process/write? | `SkipListener` + durable quarantine |
| Which records remain unprocessed or unconfirmed? | Outcome ledger/queue and missing-item reconciliation |
| Was any item both written and marked skipped? | Conflicting-state checks |
| Was any record written twice after replay? | Unique business key, target-side reconciliation |
| Did quality errors exceed job-wide policy? | Total unique faulty items and business thresholds |

**Principle:** Reconciliation must rest on **data identity and durable outcomes**, while Spring Batch counters serve as technical diagnostic signals.

## 2. Skip, Filter, Retry, and Processing States Are Not the Same

In a chunk step:

| Case | Batch Signal | Required Business Outcome |
| --- | --- | --- |
| Reader returns valid item, writer commits | `readCount` / `writeCount` per lifecycle | `APPLIED` or equivalent result |
| Reader hits skippable parse error | `readSkipCount` | `QUARANTINED` with file/line or source position |
| Processor throws skippable validation error | `processSkipCount` | `QUARANTINED` with source key |
| Writer fails on single item and skips | `writeSkipCount` | `QUARANTINED` with source key; check side effects |
| Processor returns `null` per business rule | `filterCount` | `FILTERED` if item-level reconciliation is required |
| Retry on transient error succeeds | Possible retry/rollback; not necessarily a skip | `APPLIED`, not `QUARANTINED` |
| Failure causes step `FAILED` before commit | `BatchStatus.FAILED` and checkpoint | `PENDING`/unprocessed or state needing verification |
| External API written but response lost | Batch may rollback/retry | `UNKNOWN` until verified with target |

### What Is Skip Count?

`StepExecution` has three counters:

~~~text
skipCount = readSkipCount + processSkipCount + writeSkipCount
~~~

Within one `StepExecution`, they help identify **the phase and number of recorded skips**. `skipLimit` on a fault-tolerant step applies to the execution's total skips, **not** as separate budgets per callback.

However, do not infer:

~~~text
Total unique faulty items across job
    = SUM(skipCount of all StepExecutions across all restarts)
~~~

That sum **can double-count** the same item across two attempts and fails to show which items were later fixed. Another `StepExecution` may reprocess the same source record after restart while historical metadata remains. Deduplicate by source identity and versioning rules.

### Why Doesn't `readCount` Automatically Equal Total Source Lines?

In many readers, a parse-error record throws an exception **before producing a returned item**, whereas `readCount` tracks successful reads per framework semantics. A line skipped right in the reader is not necessarily included in successfully read items. For some readers, one "item" spans multiple physical lines; some pipelines filter or merge records. Therefore:

- Do not treat `readCount` as the physical line count in a file without understanding the reader.
- `readCount + readSkipCount` is **only a secondary sanity check** for one-record-one-item readers with verified semantics.
- Similarly, do not treat `writeCount` as newly inserted SQL rows if the writer performs upserts/no-ops, aggregations, or one-to-many writes.

## 3. Define Reconciliation Invariants Before Implementation

A simple example: **one valid source record maps to at most one business output**, and every record in the snapshot must end in exactly one **terminal state**.

Notation:

- `S`: set of source keys in the **fixed snapshot**.
- `A`: set of keys `APPLIED` and confirmed in the target system.
- `F`: set of keys intentionally `FILTERED` per policy.
- `Q`: set of keys `QUARANTINED` due to skips/errors needing fixes.
- `P`: set of keys `PENDING` or `UNKNOWN` without a final conclusion.
- `M`: set of keys missing an outcome.

### Invariants When Job Auditing Is Complete

~~~text
S = A ∪ F ∪ Q     (when no pending/unknown remain)
A ∩ F = ∅
A ∩ Q = ∅
F ∩ Q = ∅
M = ∅
~~~

If the job is still running or just failed:

~~~text
S = A ∪ F ∪ Q ∪ P ∪ M
M may be non-empty and must be explained by execution state.
~~~

These set comparisons require sets defined from a **single source of truth with stable identity**. For pipelines with multiple outputs per input, aggregations, CDC updates/deletes, or one input triggering multiple business steps, substitute **appropriate invariants** (e.g., one outcome per operation, input→n output relations, amount sums/checksums) rather than mechanically applying a one-to-one formula.

### Distinguishing Current State from History

After a faulty record is fixed and replayed:

~~~text
Initially:   sourceKey=orders.csv:127  → QUARANTINED
After fix:   same sourceKey            → APPLIED
~~~

If there is only **one current state**, transition it to `APPLIED` conditionally while preserving **incident history** in a separate audit table. Deleting the old `QUARANTINED` trace makes investigating "why did the first run lack data?" difficult.

Conversely, if the source record was **edited into a new version**, clarify whether `sourceVersion` changed and whether replay creates a **new business operation** or completes the old one. That is a business decision, not counter arithmetic.

## 4. Building a Source Manifest with Durable Identifiers

Reconciliation is only meaningful when you know the **expected input**. Looking solely at items the reader successfully parsed lets parse-error lines vanish from statistics.

### For CSV or Files

A solid identity:

~~~text
(pipelineId, sourceVersion, fileId, recordNumber)
~~~

Example:

~~~text
pipelineId    = "orders-import"
sourceVersion = "batch-2026-11-26-v1"
fileId        = "orders-region-A.csv"
recordNumber  = 127
sourceKey     = "orders-region-A.csv:127"
~~~

`recordNumber` must have agreed-upon semantics: physical line, logical record (for quoted multiline CSV), or parser-defined row index. `FlatFileParseException.getLineNumber()` usually gives the reader line position, though verify with multiline/custom formats. Never use `ThreadLocal currentLine` from another worker as identity.

### For Databases

You can use:

~~~text
(pipelineId, snapshotWatermark, tenantId, primaryKey)
~~~

The snapshot/watermark must stay fixed so the same `sourceKey` points to the **same logical record** across restarts. If the source continues inserting/updating/deleting rows, use snapshot isolation, a materialized manifest, or an explicit CDC/versioning rule.

### For Message Brokers

Common options are:

- Business event ID assigned by the producer **before initial publish**;
- Or `topic + partition + offset` if identity is truly the log record and retention/replay is controlled;
- With tenant/source namespace when needed.

**Broker delivery tags**, `JobExecutionId`, and `StepExecutionId` are not stable source identities across restarts. They aid tracing/attempt tracking, not replacing business keys.

## 5. End-to-End Reconciliation Diagram

~~~mermaid
flowchart TB
    M["Source manifest / snapshot"] --> V["Reconcile by source key"]
    R["Spring Batch<br/>reader → processor → writer"] --> O[("Business output")]
    R --> L["SkipListener"]
    R --> F["Filter decision"]
    L --> Q[("Quarantine / skip audit")]
    F --> U[("Outcome ledger")]
    O --> V
    Q --> V
    U --> V
    V --> C{"Every key has a valid outcome?"}
    C -- "Yes, quality gates pass" --> P["Publish / accept"]
    C -- "No" --> I["Mismatch report<br/>quarantine / reconcile"]
    I --> X["Fix error + controlled replay"]
    X --> V
~~~

This flow reflects **business design**. `SkipListener` does not automatically create an outcome ledger or run reconciliation; tables, listeners, transactions, and publish boundaries must be implemented by the application.

## 6. Designing Manifest and Outcome Ledger Tables

Below is an **illustrative PostgreSQL model** for a one-source-record-one-outcome pipeline. To avoid losing historical state on replay, split it into:

1. `source_manifest`: fixed logical input set of the snapshot.
2. `item_outcome_current`: current outcome per source key.
3. `item_issue_history`: error/skip history per execution or attempt.
4. Business output table: actual target data with its own unique operation key.

### 6.1. Source Manifest

~~~sql
CREATE TABLE source_manifest (
    pipeline_id       VARCHAR(100) NOT NULL,
    source_version    VARCHAR(160) NOT NULL,
    source_key        VARCHAR(240) NOT NULL,
    tenant_id         VARCHAR(100),
    partition_name    VARCHAR(160),
    source_hash       VARCHAR(128),
    PRIMARY KEY (pipeline_id, source_version, source_key)
);
~~~

The manifest must be **locked before or concurrently with processing** under a consistent rule. Even if a source record fails to parse into an object, the manifest must already hold its physical/logical identity (e.g., file + record position).

### 6.2. Current Outcome

~~~sql
CREATE TABLE item_outcome_current (
    pipeline_id       VARCHAR(100) NOT NULL,
    source_version    VARCHAR(160) NOT NULL,
    source_key        VARCHAR(240) NOT NULL,
    outcome_status    VARCHAR(24) NOT NULL,
    outcome_reason    VARCHAR(100),
    last_execution_id BIGINT,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (pipeline_id, source_version, source_key),
    CONSTRAINT ck_outcome_status CHECK (
        outcome_status IN ('APPLIED','FILTERED',
                           'QUARANTINED','PENDING','UNKNOWN')
    ),
    FOREIGN KEY (pipeline_id, source_version, source_key)
        REFERENCES source_manifest (
            pipeline_id, source_version, source_key)
);
~~~

Each key has **one current status**. If a pipeline produces multiple outputs or multiple operations from one input, add `operation_type` or a relational table to prevent **false duplicates**.

### 6.3. Issue History

~~~sql
CREATE TABLE item_issue_history (
    issue_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pipeline_id       VARCHAR(100) NOT NULL,
    source_version    VARCHAR(160) NOT NULL,
    source_key        VARCHAR(240) NOT NULL,
    phase             VARCHAR(16) NOT NULL,
    reason_code       VARCHAR(100) NOT NULL,
    job_execution_id  BIGINT,
    step_execution_id BIGINT,
    partition_name    VARCHAR(160),
    occurred_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_issue_source
ON item_issue_history (
    pipeline_id, source_version, source_key);
~~~

The history table intentionally **does not make source key unique**, because the same item can legitimately produce multiple error events across runs. If audits are delivered at-least-once or written outside the transaction, add an **event ID / idempotency key** and unique constraint to distinguish **redelivering the same audit event** from **a new failure**.

### Avoid Misusing Transactions

If business output and outcome live **in the same matching DB transaction**, `APPLIED` can commit atomically with target data. However, if output is external HTTP/API/S3, writing `APPLIED` to a local DB **does not** prove the target committed. When uncertain, keep `UNKNOWN` and reconcile from the target system.

## 7. Recording Skips with `SkipListener`

Spring Batch provides three callbacks:

~~~java
public interface SkipListener<I, O> {
    void onSkipInRead(Throwable t);
    void onSkipInProcess(I item, Throwable t);
    void onSkipInWrite(O item, Throwable t);
}
~~~

| Callback | Has Item Object? | How to Determine Source Key |
| --- | --- | --- |
| `onSkipInRead` | No | File ID + line/record position from exception or reader |
| `onSkipInProcess` | Has input item | Item's business/source ID |
| `onSkipInWrite` | Has output item | Output must preserve correlation back to source ID |

`SkipListener` observes **items definitively decided to be skipped**, not every exception thrown during retries. If the processor returns `null` for a valid filter, that counts toward `filterCount` and **does not invoke `SkipListener`**.

### Example Listener Preserving Identity

~~~java
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.item.file.FlatFileParseException;

public record InputOrder(String sourceKey, String orderId) {}
public record OutputOrder(String sourceKey, String orderId) {}

public interface QuarantineSink {
    void record(String sourceKey, String phase,
                String reasonCode, String errorType);
}

public final class ReconcilingSkipListener
        implements SkipListener<InputOrder, OutputOrder> {

    private final QuarantineSink sink;
    private final String fileId;

    public ReconcilingSkipListener(
            QuarantineSink sink, String fileId) {
        this.sink = sink;
        this.fileId = fileId;
    }

    @Override
    public void onSkipInRead(Throwable error) {
        if (!(error instanceof FlatFileParseException parse)) {
            // Do not lump distinct read errors into one UNKNOWN key.
            throw new IllegalStateException(
                    "Cannot determine read skip source key", error);
        }
        String sourceKey = fileId + ":" + parse.getLineNumber();
        sink.record(sourceKey, "READ",
                "PARSE_ERROR", error.getClass().getSimpleName());
    }

    @Override
    public void onSkipInProcess(
            InputOrder item, Throwable error) {
        sink.record(item.sourceKey(), "PROCESS",
                "INVALID_ORDER", error.getClass().getSimpleName());
    }

    @Override
    public void onSkipInWrite(
            OutputOrder item, Throwable error) {
        sink.record(item.sourceKey(), "WRITE",
                "DESTINATION_REJECTED",
                error.getClass().getSimpleName());
    }
}
~~~

This is an **example contract**: `public` classes/records belong in appropriate Java files. `QuarantineSink` must be implemented with transactions/idempotency and `pipelineId`, `sourceVersion`, and `StepExecutionId` metadata in production. Reason codes cannot hardcode one value for every exception if the business needs granular classification.

### Reader Failures: Do Not Assume a Business Object Exists

A CSV parse failure may never build an `InputOrder`, so the source key **cannot** depend on `item.getOrderId()`. If a record spans multiple physical lines, explicitly define `fileId + logical record position` and test the format. To reprocess after fixing, retain a pointer to the **original snapshot** or secured quarantine store.

### `@StepScope` in Partitioning

If a listener holds per-worker `fileId`/`partitionName`, create a `@StepScope` listener with late binding:

~~~java
@Bean
@StepScope
SkipListener<InputOrder, OutputOrder> skipListener(
        QuarantineSink sink,
        @Value("#{stepExecutionContext['fileId']}")
        String fileId) {
    return new ReconcilingSkipListener(sink, fileId);
}
~~~

This snippet needs Spring's `@Bean`, `@StepScope`, and `@Value` imports. `@StepScope` creates a target listener per **worker `StepExecution`**, reducing the risk of reading the wrong mutable field from another partition in local partitioning. It **does not** automatically make `QuarantineSink` thread-safe across concurrent workers or prevent duplicate DB inserts.

If the listener is completely stateless and receives identity cleanly from the item/error, a thread-safe singleton works too. What must be avoided is a singleton mutating `currentFileId` across workers.

## 8. Transactions and Quarantine Idempotency

`SkipListener` is typically invoked near commit time in the fault-tolerant chunk lifecycle, supporting recording skips in the same transaction when infrastructure allows. **Do not** infer from this that audits sent over HTTP or a separate datasource share that transaction.

### Illustrative Crash Window

~~~mermaid
sequenceDiagram
    participant W as Worker chunk
    participant L as SkipListener
    participant Q as Quarantine DB
    participant B as Business DB
    W->>L: onSkipInProcess(item A)
    L->>Q: Write error event A
    W->>B: Write valid items
    Note over Q,B: Same transaction only if configured together
    W--xW: Crash/rollback before all states finish
    Note over Q: If Q is off-transaction, event A may already exist
    W->>L: Retry/restart: item A skipped again
    L->>Q: May emit the same event again
~~~

Minimum requirements:

1. **Stable source key** per snapshot; never generate a new UUID on each callback as the item's identity.
2. **Quarantine upsert/unique key** for **current status**; prevent two workers from inserting two current rows for the same source key.
3. **Separate audit event ID** if deduplicating/counting redeliveries; never delete valid incident history.
4. **Clear rollback semantics:** if the sink shares the transaction, audits and business writes commit or roll back together; if not, reconciliation must tolerate eventual consistency.
5. **Fail-closed when auditing is mandatory:** if quarantine cannot be persisted reliably, never silently ignore audit errors and treat the skip as successful.

### Why Can `ON CONFLICT DO NOTHING` Be Wrong?

Suppose the current outcome is already `APPLIED`, yet another worker retries and reports `QUARANTINED` for the same source key. A "last writer wins" upsert could overwrite `APPLIED`, while a blind `DO NOTHING` could mask a **state conflict**. Define allowed state transitions and inspect actual output:

| Current Outcome | New Event | Required Action |
| --- | --- | --- |
| None | Confirmed `APPLIED` | Insert `APPLIED` |
| None | Accepted skip | Insert `QUARANTINED` |
| `QUARANTINED` | Same skip event redelivered | No-op with audit dedupe |
| `QUARANTINED` | Fixed replay succeeds | Conditionally transition to `APPLIED`, retain error history |
| `APPLIED` | Same operation and payload | Valid no-op, emit no new side effect |
| `APPLIED` | Skip/error for same source key | Investigate conflict, never blindly overwrite |
| `UNKNOWN` | Provider confirms commit | Transition to `APPLIED` per evidence |
| Any | Differing source version/key meaning | Verify identity; never auto-merge |

When executing independently across multiple databases/services, state updates need concurrency controls such as unique constraints, compare-and-set, or optimistic locking depending on design.

## 9. Valid Filters Also Need a Trail for Complete Reconciliation

`ItemProcessor.process(item)` returning `null` is counted by Spring Batch as a **filter**, not a skip. `SkipListener` is **not** invoked.

~~~java
@Override
public OutputOrder process(InputOrder item) {
    if (isCancelled(item)) {
        return null; // Valid filter, no skip callback.
    }
    return transform(item);
}
~~~

If the business requires reconciling **every source key**, you must record filter decisions:

- Write filter decisions to the ledger in a post-processing step;
- Use `ItemProcessListener` to observe decisions (while still addressing rollbacks/retries and durability);
- Or replace `null` with a **decision envelope** (`APPLY` / `FILTER`) so the writer persists the outcome durably, applying business side effects only for `APPLY`.

### Illustrative Decision Envelope

~~~java
public enum DecisionKind { APPLY, FILTER }

public record OrderDecision(
        String sourceKey,
        DecisionKind kind,
        OutputOrder output,
        String reasonCode) {}

public final class OrderDecisionProcessor
        implements ItemProcessor<InputOrder, OrderDecision> {

    @Override
    public OrderDecision process(InputOrder input) {
        if (isCancelled(input)) {
            return new OrderDecision(
                    input.sourceKey(),
                    DecisionKind.FILTER, null, "CANCELLED");
        }
        return new OrderDecision(
                input.sourceKey(),
                DecisionKind.APPLY,
                transform(input), null);
    }
}
~~~

`isCancelled` and `transform` are illustrative business methods to implement in your project. The `OrderDecision` writer records `FILTERED` or writes business output + `APPLIED` **in the matching transaction**. Because the processor **does not return null**, the framework will **not increment `filterCount`** for `FILTER` decisions; track a dedicated business metric such as `filtered_outcome_count` rather than comparing incorrectly against default `filterCount`.

**Note:** If a record is filtered in one step and processed to output in another step, the state model must capture outcome scope (per step/operation) rather than treating a step-level filter as no pipeline outcome.

## 10. SQL for Reconciling Manifest, Output, and Quarantine

Assuming `source_manifest` and `item_outcome_current` follow the schema above, alongside business output table `orders_output`:

~~~sql
-- Illustrative assumptions for reconciliation queries:
-- orders_output (
--     pipeline_id, source_version, source_key,
--     tenant_id, order_id, amount_minor, ...)
~~~

Queries must scope to a fixed `pipeline_id`, `source_version`, and where appropriate tenant/snapshot/partition. Never mix multiple runs across different snapshots into one total.

### 10.1. Find Source Items Missing an Outcome

~~~sql
SELECT s.pipeline_id, s.source_version, s.source_key
FROM source_manifest s
LEFT JOIN item_outcome_current o
  ON o.pipeline_id = s.pipeline_id
 AND o.source_version = s.source_version
 AND o.source_key = s.source_key
WHERE s.pipeline_id = :pipelineId
  AND s.source_version = :sourceVersion
  AND o.source_key IS NULL
ORDER BY s.source_key;
~~~

Once all workers finish, this query should return zero rows for pipelines requiring one outcome per input. While the job is still running, unrecorded source keys are normal; cross-check progress/partition states before concluding.

### 10.2. Count Current Outcomes by Status

~~~sql
SELECT o.outcome_status, COUNT(*) AS item_count
FROM item_outcome_current o
WHERE o.pipeline_id = :pipelineId
  AND o.source_version = :sourceVersion
GROUP BY o.outcome_status
ORDER BY o.outcome_status;
~~~

This counts **unique source keys in their current state**, not skip callback invocations or historical error totals.

### 10.3. Find `APPLIED` Outcomes Missing Business Output

~~~sql
SELECT o.source_key
FROM item_outcome_current o
LEFT JOIN orders_output b
  ON b.pipeline_id = o.pipeline_id
 AND b.source_version = o.source_version
 AND b.source_key = o.source_key
WHERE o.pipeline_id = :pipelineId
  AND o.source_version = :sourceVersion
  AND o.outcome_status = 'APPLIED'
  AND b.source_key IS NULL;
~~~

This is a **critical** warning sign: the ledger claims applied yet the business row is absent. Possible causes include unsynchronized transactions/outboxes, data written elsewhere, or outcomes persisted prior to commit. For external systems, check status at the **authoritative target**, never flipping `APPLIED`/`UNKNOWN` by guesswork.

### 10.4. Find Business Outputs Not in the Manifest

~~~sql
SELECT b.source_key
FROM orders_output b
LEFT JOIN source_manifest s
  ON s.pipeline_id = b.pipeline_id
 AND s.source_version = b.source_version
 AND s.source_key = b.source_key
WHERE b.pipeline_id = :pipelineId
  AND b.source_version = :sourceVersion
  AND s.source_key IS NULL;
~~~

"Orphan" outputs can stem from workers reading the wrong snapshot, partition overlaps, cross-tenant source ID collisions, or missing identity propagation.

### 10.5. Find Duplicate Business Outputs by Operation Key

~~~sql
SELECT tenant_id, order_id, COUNT(*) AS row_count
FROM orders_output
WHERE pipeline_id = :pipelineId
  AND source_version = :sourceVersion
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1;
~~~

This query only makes sense if **each tenant/order ID may have at most one output row in the snapshot**. If an order has multiple line items or valid operations, group by the true **business operation key**. Enforce a unique constraint at the destination to block duplicates before reports ever find them.

### 10.6. Check Incompatible States

~~~sql
SELECT o.source_key, o.outcome_status
FROM item_outcome_current o
JOIN orders_output b
  ON b.pipeline_id = o.pipeline_id
 AND b.source_version = o.source_version
 AND b.source_key = o.source_key
WHERE o.pipeline_id = :pipelineId
  AND o.source_version = :sourceVersion
  AND o.outcome_status IN ('FILTERED','QUARANTINED');
~~~

If the one-input-one-output contract forbids being both filtered/skipped and applied, this result must be empty. For write skips with partial external effects, target data may genuinely exist even while current outcome says `QUARANTINED`—that is an **incident to reconcile**, not something to delete just to tidy up metrics.

## 11. Reconciling Counters in `JobRepository`

In the default Spring Batch schema, `BATCH_STEP_EXECUTION` stores counters for each `StepExecution`, including both manager and workers in partitioning.

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    ROLLBACK_COUNT,
    COMMIT_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

Note that table prefixes may differ from `BATCH_` depending on repository version/schema. `JobExplorer` is the Spring Batch API for reading metadata without relying on raw SQL.

### Why Not Sum Every `StepExecution` Row?

A partitioned job might look like:

~~~text
JobExecution #1
  managerStep                (manager metadata)
  workerStep:range-0000      COMPLETED, skip=2
  workerStep:range-0001      FAILED, skip=3

JobExecution #2 (restart of same JobInstance)
  managerStep                (new execution)
  workerStep:range-0001      COMPLETED, skip=1
~~~

Summing `2 + 3 + 1 = 6` yields **total skip observations across executions** in this illustration; it does not prove six **unique faulty source keys**. One item may have been skipped on the first attempt and encountered again on the second, or fixed and applied.

**Do not** add manager-step counters to worker-step counters without understanding how the handler aggregates statistics. The manager holds its own metadata and some counters may reflect aggregated worker totals; blind summing easily double-counts. When gathering execution stats, filter to **exact worker step names** and **the intended run**, while basing quality reporting on the deduplicated outcome ledger.

### Recommended Summary Table

| Metric | Unit | Trusted Source |
| --- | --- | --- |
| Expected input items | Unique source keys | Manifest |
| Applied items | Unique source keys/operations with commit evidence | Business store + outcome |
| Filtered items | Source keys with final filter decision | Outcome ledger |
| Quarantined items | Unresolved faulty source keys | Quarantine + current outcome |
| Pending/unknown | Undecided source keys | Outcome/intent/queue |
| Read/process/write skips | Skip events in one execution | `StepExecution` counters |
| Retry attempts | Operation retry attempts | Retry metrics/logs |
| Outcome conflicts | Source keys with inconsistent state | Reconciliation queries |

`skipCount` and `quarantinedUniqueCount` **do not have to match** across attempts: the former describes framework execution, while the latter describes current data status requiring action.

## 12. Data Partitioning: Per-Worker and Job-Wide Reconciliation

In partitioning, each worker `StepExecution` has its own `ExecutionContext`. If the manager creates 8 partitions and each worker sets `skipLimit(10)`, **there is no default job-wide limit of 10 skips**: workers can each consume their own budgets.

### Two-Level Reconciliation

**Worker/partition level** pinpoints local issues:

- Assigned input range, file/tenant, and partition key;
- Expected source keys in that slice;
- Counts of applied/filtered/quarantined/pending;
- `readSkipCount`/`processSkipCount`/`writeSkipCount`;
- Error rate using the **true source denominator**, not just `readCount`.

**Job/snapshot level** enforces global policy:

- Total unique source keys and total current outcomes;
- Total errors by business/tenant/data category;
- Missing or duplicate items;
- Breaches of job-wide quality limits;
- Status of all workers, including restart attempts;
- Whether results may be published.

### Partition Overlap Is Not a `SkipListener` Bug

Suppose both `range-0000` and `range-0001` read ID 500 due to overlapping SQL predicates. Each worker has its own `@StepScope`, skip counters look fine, yet the same business ID appears twice in outputs/audits.

Verify:

~~~text
inputKeys(partitionA) ∩ inputKeys(partitionB) = ∅
union(inputKeys(all partitions)) = expectedSnapshotKeys
~~~

For inputs that **intentionally** span multiple partitions, define an appropriate operation key so valid processing is not flagged as overlap.

## 13. Retry, Rollback, Restart, and Remote Messaging

### 13.1. Retries Increase Call Counts Without Creating Skips

If the processor hits a transient error twice and succeeds on the third try, the item is **not a skipped item**. Inserting a quarantine row every time the processor throws **inflates error counts**.

Only write `QUARANTINED` when the item is genuinely skipped under policy, or log attempts in a separate table with **transient error** semantics without treating them as final outcomes.

### 13.2. Rollback Must Preserve Audit Integrity

When the same transaction guards both business output and quarantine/outcome, rolling back an uncommitted chunk rolls back the corresponding ledger/audit rows too.

If audits are sent to a broker or another database, the audit store may receive events despite a chunk rollback; use an **idempotent consumer**, transactional outbox, or reconciliation—never rely on the listener firing once.

### 13.3. Restart Does Not Automatically Fix Skipped Items

A partition that reaches `COMPLETED` after skipping 8 items typically **will not rerun** when the job restarts because another partition `FAILED`. Those eight items still require a **dedicated quarantine and replay workflow** to remediate.

When restarting an incomplete partition, `JobExecution`/`StepExecutionId` may change; keep **partition key → input snapshot/range** stable and deduplicate audits by source key.

### 13.4. Remote Chunking

In remote chunking, the manager sends chunk requests and awaits replies. If a worker commits and then loses its reply, the broker may redeliver the request; writers/processors may re-execute old items.

- Deduplicating chunk request IDs reduces wasted work, yet **does not replace item-level idempotency** if partial non-transactional side effects occurred.
- A duplicate reply does not mean a business effect occurred twice.
- Use business keys to reconcile outputs/quarantine; keep request/attempt correlation for transport troubleshooting.

### 13.5. Remote Partitioning

In remote partitioning, an old worker may still be running when the manager deems it timed out. A new worker can pick up the same partition; both risk writing outcomes/audits for the same source key.

Enforce unique constraints in target systems, claims/leases/fencing when single active ownership is required, and reconciliation rules. A new `StepExecutionId` does not create a **new item**. An `AtomicInteger` or `ConcurrentHashMap` in one JVM does not solve cluster-wide reconciliation.

## 14. Quality-Driven Publish Gates

Reconciliation should drive concrete decisions. For critical pipelines, write outputs to **staging** and publish only after approved checks pass.

**Illustrative** policy example, not default values:

| Condition | Example Threshold | If Violated |
| --- | --- | --- |
| Source items missing outcome | `0` | Block publish, investigate input/processing |
| Duplicate business operations | `0` | Block publish, reconcile |
| `APPLIED` outcome without output | `0` | Block publish, inspect transactions |
| `UNKNOWN` items in target system | `0` for mandatory financial steps | Block publish, verify with provider |
| Routine data-error `QUARANTINED` items | ≤ 0.05% of snapshot and ≤ 100 items | Block if policy exceeded |
| Errors in critical data category | `0` | Zero skips accepted |
| All workers `COMPLETED` | Required for full publish | Block publish if any worker failed/stopped |

### Why Can't Post-Run Checks Undo All Side Effects?

If workers already executed payments or emitted messages directly downstream, a final publish gate **cannot** recall those transactions. When pre-publication auditing is mandatory, design staged outputs/outboxes and explicit publish boundaries from the start.

### Per-Tenant / Per-Partition Constraints

The job-wide error rate may look tiny while 100% of one small tenant's input was skipped. Add guardrails per tenant, file, source, and critical segment. Never rely solely on an absolute per-worker `skipLimit`, as record counts across partitions can skew heavily.

## 15. Testing Reconciliation with Known-Answer Data

### 15.1. Minimal Fixture

Suppose a snapshot has 8 source records:

| Source Key | Scenario | Expected Outcome |
| --- | --- | --- |
| `file-A:1` | Valid, written successfully | `APPLIED` |
| `file-A:2` | CSV parse error line | `QUARANTINED / READ` |
| `file-A:3` | Valid but status `CANCELLED` | `FILTERED` |
| `file-A:4` | Missing mandatory order code | `QUARANTINED / PROCESS` |
| `file-A:5` | Valid, written successfully | `APPLIED` |
| `file-A:6` | Writer rejects individual item | `QUARANTINED / WRITE` |
| `file-A:7` | Retries timeout then succeeds | `APPLIED` |
| `file-A:8` | Valid, written successfully | `APPLIED` |

Final expectations:

~~~text
Source keys = 8
APPLIED     = 4
FILTERED    = 1
QUARANTINED = 3
PENDING     = 0
UNKNOWN     = 0
MISSING     = 0

4 + 1 + 3 = 8
~~~

These are **business outcome** counts for the fixture. Spring Batch counters can serve as secondary checks, never replacing identity-based assertions.

### 15.2. Checking Outcomes by Source Key

An integration test can query the outcome ledger directly after the job completes:

~~~java
@Test
void reconcilesAllEightOutcomeCases() {
    // Assumes test fixture file-A:1..8 was seeded,
    // pipelineId/sourceVersion are known, and the job has run.

    Map<String, String> outcomes = jdbc.query(
            """
            SELECT source_key, outcome_status
            FROM item_outcome_current
            WHERE pipeline_id = ? AND source_version = ?
            """,
            rs -> {
                Map<String, String> values = new HashMap<>();
                while (rs.next()) {
                    String prior = values.put(
                            rs.getString("source_key"),
                            rs.getString("outcome_status"));
                    if (prior != null) {
                        throw new IllegalStateException(
                                "Duplicate source key in outcome query");
                    }
                }
                return values;
            },
            "orders-import", "snapshot-fixture-01");

    assertEquals(8, outcomes.size());
    assertEquals("QUARANTINED", outcomes.get("file-A:2"));
    assertEquals("FILTERED", outcomes.get("file-A:3"));
    assertEquals("QUARANTINED", outcomes.get("file-A:4"));
    assertEquals("QUARANTINED", outcomes.get("file-A:6"));
    assertEquals("APPLIED", outcomes.get("file-A:7"));
}
~~~

This is an **illustrative integration test snippet**, requiring `JdbcTemplate`, `HashMap`, `Map`, JUnit 5, a test database, schema, and real job/configuration. Additional tests should verify:

- Manifest has exactly 8 keys and the manifest key set **equals** the outcome key set.
- `APPLIED` keys have accurate output amounts/tenants/business IDs.
- `QUARANTINED` keys have accurate phases/reasons.
- No key holds two outcomes or duplicate business operations.
- Per-worker skip/read/write counters match expectations with real reader/processor/writer.

To verify a **record classified as a `READ` skip** on parse failure, ensure the test fixture and manifest still include `file-A:2` even though the reader never constructed an `InputOrder`.

### 15.3. Required Failure Matrix

| Test | What to Prove |
| --- | --- |
| `skipLimit(3)` with exactly 3 faulty items | Three items quarantined; does not fail merely by hitting the limit |
| Fourth faulty item | Worker `FAILED`; fourth item not treated as an accepted skip |
| Non-skippable error | Fails per policy; does not create a bogus `QUARANTINED` outcome |
| Processor returns `null` | Filtered item recorded via dedicated mechanism if reconciliation requires it |
| Retry then succeeds | Item not in active quarantine; valid output exists |
| Chunk rollback after skip event | Audit not wrongly duplicated; final outcome consistent |
| Restart same `JobInstance` | Source identity/manifest unchanged; attempts not double-counted |
| `COMPLETED` partition that skipped items | Old items stay quarantined until separate replay |
| Two workers with same key | Unique constraint/state transition prevents overwrite |
| Source version changes | Old checkpoint/source key not reused on altered data |
| Remote chunk reply lost | Redelivery creates no double business effect |
| External writer times out after commit | `UNKNOWN` outcome reconciled, never auto-marked `APPLIED` |
| Audit/quarantine sink fails | Follows mandatory policy: fail-closed or reliable compensation |
| Missing output despite `COMPLETED` metadata | Publish gate catches mismatch |
| Fixed quarantine replayed | Outcome becomes `APPLIED`, error history preserved |

### Testing with Real Concurrency

When testing partitions, run multi-worker executors against a real database or Testcontainers where appropriate. Two workers handling the same source key must be arbitrated by DB unique constraints/state machines; never rely solely on a JVM-local `synchronized` service to prove remote safety.

## 16. Performance When Reconciling Millions of Records

Per-source-key reconciliation incurs storage and query costs. Yet dropping identity to "just compare totals" loses the ability to prove zero gaps or duplicates. Balance accuracy against cost:

| Technique | Benefit | Condition |
| --- | --- | --- |
| Index `(pipeline_id, source_version, source_key)` | Fast manifest/outcome joins | Keys share identical semantics across tables |
| Partition tables by source version/time | Shrinks working set size | Never drop history before restart/replay windows close |
| Reconcile per partition then snapshot-wide | Pinpoints local issues, optimizes queries | Union of partitions must match snapshot |
| Aggregated counts / materialized views | Faster dashboards | Never replaces key-level mismatch queries |
| Unique constraints on business operations | Blocks double effects early | Must handle payload conflicts properly |
| Durable staging/quarantine | Enables fixes and post-validation publish | Clear retention and access controls |
| Careful batching/upserts | Boosts throughput | Must preserve audits, transactions, and idempotency |

If multiple workers write to one outcome table, measure lock waits, connection pools, I/O, `JobRepository` latency, and ledger insert speed. Increasing `gridSize` while the DB is saturated can reduce throughput. Optimize based on **observed bottlenecks**, never by dropping unique keys or ACKing early for speed.

### Metrics to Monitor

- `expected_source_items`, `applied_unique_items`, `filtered_unique_items`, `quarantined_unique_items`, `pending_items`, `unknown_items`.
- `missing_outcome_items`, `output_without_source_items`, `outcome_conflict_items`.
- `readSkipCount`, `processSkipCount`, `writeSkipCount` per worker/attempt.
- Retry/rollback counts, commit time, quarantine write latency, reconcile duration.
- Items awaiting replay, oldest item age, successfully fixed items.
- Files/tenants/partitions breaching quality thresholds.

Never put per-record `sourceKey` or `StepExecutionId` into Prometheus labels: cardinality will explode. Use audit tables and logs/tracing for detailed identities, aggregating metrics by pipeline, error category, and partition group.

## 17. Runbook When Mismatches Are Detected

1. **Freeze reference source:** Record `pipelineId`, source version/snapshot, manifest, input file hashes, and window.
2. **Identify `JobInstance`:** Inspect identifying `JobParameters`, plus executed/restarted `JobExecution` and `StepExecution` records.
3. **Isolate mismatch type:** Missing outcome, `APPLIED` lacking output, orphan output, duplicate operation, or filter/skip confusion?
4. **Trace skip events:** Inspect `readSkipCount`/`processSkipCount`/`writeSkipCount` and quarantine by source key, phase, reason, and partition.
5. **Inspect transactions:** Did audit/ledger and business output commit in the same transaction? Are there external HTTP/broker side effects?
6. **Verify input plan:** Did partition keys/ranges/files/snapshots shift between the initial run and restart? Any overlapping or missing ranges?
7. **Check concurrency:** Any mutable singletons, uncleaned `ThreadLocal` values, lingering old workers, or broker redeliveries?
8. **Block publish if severe:** Never release incomplete/duplicate data, especially for financial or sensitive workloads.
9. **Controlled remediation and replay:** Use stable quarantine source keys and business operation IDs; never delete `JobRepository` metadata or dedupe keys manually.
10. **Re-reconcile:** Verify current states, incident history, and actual outputs; publish only when all mandatory checks pass.

### Never "Make Numbers Match" by Editing Metadata

Avoid `UPDATE BATCH_STEP_EXECUTION SET WRITE_COUNT = ...` or deleting `ExecutionContext` to force restarts. Batch metadata reflects execution history and checkpoints; manual edits can break recovery without fixing business outputs. Resolve discrepancies through code, policy, ledgers, and supported restart/replay mechanisms.

## 18. Case Study Exercise

A job imports 8 million customers from 32 CSV files split across 16 partitions. Each worker has `skipLimit(10)`. After the first run, three workers complete after skipping 18 parse-error records total; one worker fails due to a DB connection error. On restart, the failed worker reprocesses and succeeds. The dashboard sums `readSkipCount` across all `StepExecution` records and reports 23 skips, while the quarantine table holds 18 unique source keys. Meanwhile, the target output contains two extra records absent from the manifest.

The ops team suggests deleting five quarantine entries to match the skip sum, updating the Batch worker `status` values to `COMPLETED`, and publishing immediately.

**Questions:**

1. Why do 23 skip observations not necessarily equate to 23 unique faulty source records?
2. How do you identify the 18 parse-error records when the reader never built a business object?
3. Why must the two outputs absent from the manifest be investigated independently of skip totals?
4. If skipped items in `COMPLETED` partitions are corrected, will restarting the job automatically reprocess them?
5. How can you determine whether a worker retry caused duplicate external side effects?
6. What conditions must pass before publication is allowed?

**Answer Guidance:** Distinguish per-`StepExecution` counters from unique source keys across attempts; use `sourceVersion + fileId + logical record position` for parse errors. The two orphan outputs could come from SQL overlap, wrong tenant/snapshot mapping, or duplicate writer writes, requiring inspection of the business operation ledger. Items skipped in completed partitions require a dedicated replay workflow; never manually alter `JobRepository` metadata. Reconcile input/output/filter/quarantine/pending completely, verify idempotency and external effects, preserve audit history, and only then open the publish gate.

## References

- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): `skip`, `skipLimit`, and classification.
- [Spring Batch Reference — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): `SkipListener` and chunk listeners.
- [Spring Batch API — SkipListener](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/SkipListener.html): `onSkipInRead`, `onSkipInProcess`, `onSkipInWrite`.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retries and transient errors.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and replay.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning and concurrency.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking/partitioning.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_STEP_EXECUTION` and `ExecutionContext`.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transactions and commit boundaries.

> **Key Takeaway:** Reconciling skipped items is not just `SUM(skipCount)`. It is proving that **every source key in the snapshot has a valid outcome**, skips are recorded with durable identities and specific reasons, and there are zero missing/duplicate items or unconfirmed off-transaction effects. As jobs scale across partitions and restarts, rely on manifests, audits, idempotency, and publish gates as the **business source of truth**, while using Spring Batch counters for technical diagnostics.

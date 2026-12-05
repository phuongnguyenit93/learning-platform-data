# Input-Output Reconciliation in Spring Batch

> **Chapter:** Operations  
> **Module:** `SPRING_BATCH_SCALING_OPERATIONS` — scaling Spring Batch for high-volume workloads using multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, guaranteeing thread safety, retry/restartability, and selecting architectures aligned with real resources.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between **a job completing successfully**, **Spring Batch counters**, and **business outcomes verified by reconciliation**.
2. Design fixed input sets, business keys, filter/skip rules, and output datasets to detect missing, extra, duplicate, or mismatched records.
3. Build reconciliation across counts, control totals, keys, and content, including when a single input item generates multiple output items.
4. Aggregate results across multi-threaded steps, remote chunking, and remote partitioning without double-counting during retries/restarts.
5. Operate a reconciliation lifecycle with explicit states, evidence, alerts, and clear remediation workflows for discrepancies.

## 1. Why Must Batch Jobs Reconcile?

Suppose a payment system uses Spring Batch to import **10 million transactions**. The job finishes with `BatchStatus.COMPLETED`. That indicates execution completed according to the application's configuration, yet it does not prove those 10 million transactions produced **exactly 10 million business outcomes**.

Several failures can slip past status checks:

- A writer commits to the database and the worker dies before sending an acknowledgment; the broker redelivers the chunk and the system may write duplicates.
- A partition is omitted or assigned twice due to faulty range configuration.
- A reader query lacks proper filters, missing records or repeating records when the source mutates mid-run.
- Skips/filters are enabled without an audit list explaining which records were excluded.
- A writer calls an external API; a request timeout occurs **after** the API already executed the side effect.
- An aggregation job completes successfully with an incorrect monetary total due to rounding, exchange rate drift, or reading the wrong period.
- Dashboards count only `StepExecution` metrics without verifying actual target tables.

**Reconciliation** is the independent verification that the output dataset corresponds accurately to the **eligible input dataset**, under predefined transformation, exclusion, timing, and uniqueness rules.

**Key point:** `COMPLETED` is an operational status signal; `RECONCILED` must be established independently by business verification backed by source and target evidence.

### Three layers of evidence

| Layer | Question | Typical data sources |
|---|---|---|
| **Execution** | How did the job/step run, and were there retries/skips/rollbacks? | `JobRepository`, `JobExecution`, `StepExecution`, logs |
| **Data** | Which keys and values actually exist in source and target? | Source snapshot, output tables, ledger, independent counts |
| **Business** | Do results satisfy rules, processing period, and control totals? | Eligibility rules, reconciliation manifest, monetary/unit totals |

Missing any one layer can lead to false conclusions. For instance, `writeCount=100000` does not prove 100,000 unique records exist in the database; `COUNT(*)=100000` also does not guarantee the **exact 100,000 required keys** were processed.

## 2. Define the Reconciliation Contract Before Running

A reconciliation problem requires a **data contract** concrete enough to be recomputed the next day:

| Component | What to lock down | Example |
|---|---|---|
| `batchId` / business period | Which dataset belongs to one logical run? | `settlement-2026-11-26` |
| Input window | Up to what timestamp and in which timezone? | `event_time` on day D in `Asia/Ho_Chi_Minh` |
| Snapshot / watermark | How is the input frozen while the source keeps receiving writes? | `snapshotId=S9824`, `sourceMaxLsn=...` |
| Business key | Uniquely identifies one logical unit of work across retries/restarts | `merchantId + transactionId` |
| Transformation rule | One input → one output, multiple outputs, or aggregation? | One eligible transaction → one settlement row |
| Approved exclusions | Which filtered/skipped records are valid? | Cancelled before cutoff, approved reason codes |
| Control assertions | Which counts, sums, key sets, and field checks must match? | `COUNT`, `SUM(amount)`, missing/extra/duplicate checks |
| Source/target lag | When is data stable enough to reconcile? | Once CDC or external sink reaches watermark |
| Owner and action | Who signs off, resolves mismatches, and authorizes reruns? | Job operator + data owner |

### 2.1. Lock a snapshot to avoid comparing two different sets

If a reader runs for an hour while new rows land in the source table, a post-job `COUNT(*)` may exceed what the reader actually saw. That is **scope drift**, not necessarily a worker bug.

Common approaches:

1. Lock an upstream `snapshotId` and persist an immutable manifest/key table for the run period.
2. Use a `batchId`, event-time cutoff, and fixed high-water mark / CDC offset, documenting rules for late-arriving events.
3. Use a snapshot transaction or database snapshot where appropriate, balancing transaction lifespan and scalability; avoid holding a read transaction open for hours just to "freeze" data.

During reconciliation, **re-read the exact same logical snapshot**, rather than issuing "count everything currently in the table" if that represents a moving target. Persist `snapshotId`, `batchId`, `cutoff`, business rule version, and manifest fingerprint as evidence while avoiding raw PII in `JobParameters` or logs.

### 2.2. Define sets before writing formulas

For a **one-input-produces-at-most-one-output** problem, denote:

- `I`: set of **unique input keys** present in the locked snapshot.
- `F`: set of keys validly filtered out by business rules.
- `S`: set of keys validly skipped that are **approved** or permitted exclusions.
- `O`: set of keys with valid, committed outputs.

The expected invariant is:

```text
I = O union F union S
O intersect F = empty
O intersect S = empty
F intersect S = empty

|I| = |O| + |F| + |S|
```

Yet **equal counts alone are insufficient**: `O` could contain one wrong key and miss one valid key, leaving the total count unchanged. Always check discrepancies by **key**. Never mark `S` valid merely because `StepExecution` recorded skips; verify the specific business keys and approved reason codes.

If business rules prohibit skips, `S` must be empty. If the input contains legitimate duplicate records, define the business key and deduplication rule before applying the formula.

## 3. Reading Spring Batch Counters Accurately

Spring Batch stores metadata per `JobExecution` and `StepExecution`; common counters include:

| `StepExecution` attribute | Practical meaning | Limitations for reconciliation |
|---|---|---|
| `readCount` | Items successfully returned by the reader in that step | Does not automatically equal rows in the source snapshot |
| `writeCount` | Items successfully passed through the writer per step stats | Does not prove final persisted business row count |
| `filterCount` | Items dropped by the processor, typically by returning `null` | Does not list the specific filtered business keys |
| `readSkipCount` | Skips during reading | Skipped records may need tracing from error stores to reconcile |
| `processSkipCount` | Skips during processing | Must verify reason codes and skip authorization |
| `writeSkipCount` | Skips during writing | May involve multiple writer invocations/retries; inspect closely |
| `rollbackCount` | Rollbacks recorded by the step | Indicates failure/retry cost; not equivalent to lost records |
| `status`, `exitStatus` | Execution lifecycle state and result | Does not replace business reconciliation |

**Never apply a rigid formula** like `readCount = writeCount + filterCount + skipCount` universally. It breaks when:

- Readers/processors/writers are not 1-to-1, writers call external APIs, or one item expands into multiple rows.
- A read skip happens **before** a valid item is materialized, or items undergo retries/rollbacks.
- Skips/retries occur across transaction boundaries or involve non-transactional side effects.
- Output rows can be updated or deleted after the batch writes them.

Use counters to **spot anomalies and narrow scope**, then confirm with independent source/target checks. Always scope metrics to the **exact `JobExecution` and `StepExecution`**; restarting a job creates a new `JobExecution` under the same `JobInstance`, so blindly summing counters across attempts double-counts work.

### 3.1. Three counts to distinguish

```text
readCount       = items successfully read by reader in a step execution
writeCount      = items successfully processed by worker/writer per step stats
business count  = distinct business keys committed and present at the target
```

They relate to one another, yet **are not always equal**. When a writer receives 1 item and inserts into 3 tables, `writeCount` reflects items passed to the writer, not the total row count across all 3 tables.

### 3.2. Why restart counters easily mislead

Suppose execution #101 writes 600,000 rows and fails; execution #102 restarts and writes the remaining 400,000 rows. Ultimately, source and target hold exactly 1 million unique keys. Blindly summing `readCount` or other counters across executions can exceed 1 million because re-read chunks and retries are counted again.

Primary reconciliation must rely on **business keys and batch scope**; per-execution metadata serves to explain discrepancies, timings, and root causes.

## 4. Four Layers of Reconciliation

No single check proves complete correctness. Implement layered checks from cheapest to deepest:

| Layer | Check | What it catches | Limitations |
|---|---|---|---|
| 1. **Counts** | `COUNT(*)` by batch and outcome type | Obvious missing or surplus rows | Missing and extra records can cancel out |
| 2. **Control totals** | `SUM(amount)`, debit/credit counts, unit totals | Financial or aggregate attribute errors | Opposite errors can cancel out |
| 3. **Business key set** | Anti-join / set difference, duplicate check | Missing keys, foreign keys, double processing | Does not verify field values per key |
| 4. **Content** | Join by key, compare normalized values | Wrong amounts, statuses, rule versions | Requires agreed transformation rules |

For financial or entitlement systems, count checks alone are rarely sufficient. Record an overall state of `MATCHED` only when **all mandatory layers** pass.

### 4.1. One input generating multiple outputs

For example, a single source transaction produces 3 accounting entries (debit, credit, fee). Here `|I|=|O|` no longer holds. Define:

```text
Each eligible transaction must produce exactly:
  1 debit leg + 1 credit leg + 1 fee leg (when fee applies)
For every transaction_id:
  SUM(ledger_line.amount_signed) = 0  (when double-entry rules require balance)
No output transaction_id outside the locked source set.
```

Reconciliation must verify **line counts by leg type**, parent-child integrity, and per-transaction balance. A global sum of 0 can still hide one transaction off by +100 and another off by -100.

### 4.2. Many inputs aggregating into one output

For example, aggregating 1 million transactions by `merchant_id + settlement_date`. Reconcile by **group** and formula:

```text
SUM(source.amount WHERE eligible, grouped by merchant/date)
  = output.net_amount + adjustments_defined_by_business_rule
```

Never compare raw table row counts when outputs are aggregated; verify **cardinality and transformation functions** directly.

## 5. SQL Examples for Input-Output Reconciliation

These examples use **PostgreSQL** and assume a 1-to-1 rule: each locked input record either produces one output with matching amount or appears in an approved exception table. The tables below are **illustrative business tables**, not built-in Spring Batch metadata tables.

### 5.1. Control schema

```sql
CREATE TABLE recon_input (
    batch_id         TEXT NOT NULL,
    work_key         UUID NOT NULL,
    expected_amount  NUMERIC(18, 2) NOT NULL,
    source_partition INT NOT NULL,
    PRIMARY KEY (batch_id, work_key)
);

CREATE TABLE recon_output (
    batch_id        TEXT NOT NULL,
    work_key        UUID NOT NULL,
    actual_amount   NUMERIC(18, 2) NOT NULL,
    applied_version INT NOT NULL,
    PRIMARY KEY (batch_id, work_key)
);

CREATE TABLE recon_exception (
    batch_id       TEXT NOT NULL,
    work_key       UUID NOT NULL,
    reason_code    TEXT NOT NULL,
    approved       BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (batch_id, work_key)
);
```

The `PRIMARY KEY (batch_id, work_key)` constraint on the output table prevents **two rows for the same logical work item** and enables safe retries. If a writer attempts to re-insert a key, the application must distinguish "identical outcome" from "value conflict"; never blindly swallow `DuplicateKeyException`.

### 5.2. Reconciling counts and monetary totals

```sql
-- Locked source snapshot
SELECT COUNT(*) AS source_rows,
       COALESCE(SUM(expected_amount), 0) AS source_amount
FROM recon_input
WHERE batch_id = :batch_id;

-- Persisted outputs
SELECT COUNT(*) AS output_rows,
       COALESCE(SUM(actual_amount), 0) AS output_amount
FROM recon_output
WHERE batch_id = :batch_id;

-- Validly excluded keys
SELECT COUNT(*) AS approved_exception_rows
FROM recon_exception
WHERE batch_id = :batch_id AND approved = TRUE;
```

When approved exceptions exist, subtract **the sum of those exact excluded inputs**, rather than enforcing `source_amount - output_amount = 0` blindly. Example:

```sql
SELECT COALESCE(SUM(s.expected_amount), 0) AS approved_excluded_amount
FROM recon_input s
JOIN recon_exception e
  ON e.batch_id = s.batch_id
 AND e.work_key = s.work_key
WHERE s.batch_id = :batch_id
  AND e.approved = TRUE;
```

When amounts are preserved 1-to-1, the invariant is:

```text
source_rows   = output_rows + approved_exception_rows
source_amount = output_amount + approved_excluded_amount
```

These two equations hold only after confirming **exceptions are a subset of the source and disjoint from outputs**, and when amounts are untransformed. Verify that via the key-level queries below.

### 5.3. Finding inputs missing an output or approved exception

```sql
SELECT s.work_key
FROM recon_input s
LEFT JOIN recon_output o
  ON o.batch_id = s.batch_id
 AND o.work_key = s.work_key
LEFT JOIN recon_exception e
  ON e.batch_id = s.batch_id
 AND e.work_key = s.work_key
 AND e.approved = TRUE
WHERE s.batch_id = :batch_id
  AND o.work_key IS NULL
  AND e.work_key IS NULL
ORDER BY s.work_key;
```

Every returned row is an **unexplained input**: neither an output nor an approved exception exists. In production, use `COUNT` or keyset pagination to avoid loading millions of keys into memory.

### 5.4. Finding outputs not belonging to the locked input

```sql
SELECT o.work_key
FROM recon_output o
LEFT JOIN recon_input s
  ON s.batch_id = o.batch_id
 AND s.work_key = o.work_key
WHERE o.batch_id = :batch_id
  AND s.work_key IS NULL
ORDER BY o.work_key;
```

Unexpected outputs point to **wrong batchId, reading the wrong period, leftover side effects from a prior job, or reprocessing under mismatched keys**.

### 5.5. Finding keys present in both output and exclusions

```sql
SELECT o.work_key
FROM recon_output o
JOIN recon_exception e
  ON e.batch_id = o.batch_id
 AND e.work_key = o.work_key
WHERE o.batch_id = :batch_id
  AND e.approved = TRUE;
```

A key that both produced output and got counted as "excluded" can make count equations look balanced while business state is corrupted.

### 5.6. Finding value mismatches by key

```sql
SELECT s.work_key,
       s.expected_amount,
       o.actual_amount
FROM recon_input s
JOIN recon_output o
  ON o.batch_id = s.batch_id
 AND o.work_key = s.work_key
WHERE s.batch_id = :batch_id
  AND s.expected_amount IS DISTINCT FROM o.actual_amount;
```

Here monetary values use `NUMERIC(18,2)` for exact-precision comparisons. For financial amounts, explicitly specify **currency, scale, rounding rules, timezones, and FX/discount exceptions**. Avoid `FLOAT/DOUBLE` and naive floating-point equality checks for monetary data.

### 5.7. Checking invalid exceptions

```sql
-- Unapproved exceptions or exceptions lacking a matching input.
SELECT e.work_key, e.reason_code, e.approved
FROM recon_exception e
LEFT JOIN recon_input s
  ON s.batch_id = e.batch_id
 AND s.work_key = e.work_key
WHERE e.batch_id = :batch_id
  AND (e.approved = FALSE OR s.work_key IS NULL);
```

Never treat every row in an exception table as valid simply because it has a text reason. Enforce a controlled reason-code catalog, approval status, and explicit reprocessing policy.

### 5.8. Detecting duplicates in unconstrained sinks

For legacy target tables lacking unique constraints or raw staging tables, check:

```sql
SELECT batch_id, work_key, COUNT(*) AS copies
FROM legacy_output_without_unique_key
WHERE batch_id = :batch_id
GROUP BY batch_id, work_key
HAVING COUNT(*) > 1;
```

`legacy_output_without_unique_key` is a **placeholder table name**—replace it with your actual table. On `recon_output` with its primary key above, duplicate rows for the exact same key are already blocked by the database; you still must verify whether business logic could emit duplicates under **different keys**.

## 6. Control Manifests and Per-Partition Reconciliation

At high scale, scanning entire tables after every retry is expensive. A common pattern is an immutable **control manifest** keyed by `batchId + partitionKey`, generated from the source prior to processing.

Illustrative logical structure:

```json
{
  "batchId": "settlement-2026-11-26",
  "snapshotId": "snapshot-9824",
  "partitionKey": "range-010",
  "ruleVersion": 3,
  "sourceCount": 125000,
  "sourceAmount": "4852109301.00",
  "expectedOutputType": "one-to-one",
  "manifestHash": "sha256-of-canonical-manifest"
}
```

`manifestHash` here is **illustrative**; production hashes must be computed from a well-defined canonical representation (field ordering, types, encoding, delimiters, nulls, normalization). Store a hash only if it can be recomputed independently from the same snapshot. **Aggregate hashes never replace** key-set and value checks; ad-hoc XOR/checksum tricks can mask errors.

### 6.1. Partition slice isolation

With remote partitioning, ensure partitions:

- **Completely cover** the snapshot's key space without gaps.
- **Are disjoint** by business key, unless an algorithm intentionally permits overlap with idempotent writes.
- Maintain stable partition names/IDs across retries and restarts.
- Produce per-partition control totals that sum cleanly to the full-batch manifest totals.

```mermaid
flowchart TD
    S[Fixed source snapshot] --> M[Full-batch control manifest]
    M --> P1[Partition 1]
    M --> P2[Partition 2]
    M --> P3[Partition N]
    P1 --> R1[Check count, sum, keys]
    P2 --> R2[Check count, sum, keys]
    P3 --> R3[Check count, sum, keys]
    R1 --> A[Aggregate evidence]
    R2 --> A
    R3 --> A
    A --> D{Matches full batch?}
    D -->|Yes| OK[MATCHED]
    D -->|No| FAIL[MISMATCH]
```

Because a partition can be retried, key reconciliation records by **business partition key + batchId + snapshotId**, not per worker launch attempt. Summing control records across every restarted `StepExecution` easily double-counts results.

### 6.2. Handling partition skew

If partition 1 holds 90% of high-value transactions while other partitions hold very few, counting completed partitions says little about true business progress. Also track per-partition input counts, output counts, monetary totals, and latency. You may adjust `gridSize`, partitioning strategy, or connection pools, provided key partitioning and restart semantics remain intact.

## 7. Reconciliation Across Spring Batch Scaling Models

### 7.1. Multi-threaded step

Threads share step configuration, yet readers/writers may not be thread-safe depending on implementation. When unsafe reader access causes duplicate reads, `writeCount` alone cannot explain why target data is wrong.

Recommendation: choose concurrency-safe readers/writers, enforce keys/idempotency at the sink, and reconcile by **business key**, never assuming write order matches read order. With paging readers, account for source mutations occurring mid-pagination.

### 7.2. Parallel steps

Multiple steps may process separate datasets or dependent stages. Define a **reconciliation contract per data stream** before rolling up overall reconciliation. Never add `writeCount` across two steps if step two simply transforms step one's output—doing so counts the same logical data twice.

### 7.3. Remote chunking

The manager reads items and dispatches `ChunkRequest`s; workers process/write and return `ChunkResponse`s. Distinguish three cases:

1. Worker did not write yet; message redelivered: normal reprocessing.
2. Worker committed data, but reply was lost: manager thinks the request is incomplete even though output exists.
3. Manager restarts and re-dispatches part of the data: writers encounter duplicate business keys.

The **primary source of truth** is actual sink state backed by idempotent keys, not `ChunkResponse` counts or broker acks. Reconcile request/reply backlogs, DLQs, and `JobRepository` status alongside the control manifest for expected data.

### 7.4. Remote partitioning

The manager distributes partitions; workers execute a step per partition with corresponding step metadata. Reconcile:

- Each **logical partition's** output against the source keys assigned to that partition.
- `StepExecution` status per partition, including restarted attempts.
- Full-job output by `batchId`, without double-counting multiple attempts of the same partition.

Where both a manager step and worker steps exist, know which step carries real work counts; never blindly sum manager counters with worker counters.

### 7.5. Side effects outside transactions

If a writer sends HTTP requests or messages to external systems, `COMPLETED` and `writeCount` do not prove the receiver committed. Use one of:

- Downstream receipts/acks keyed by `operationKey` allowing status lookup.
- Transactional outbox plus idempotent consumers tracking dispatch and confirmation states.
- Independent target-side reconciliation or confirmation service with watermarks for eventual consistency.

Never blindly replay every request just because a reply timed out: verify whether the earlier side effect already succeeded.

## 8. Retry/Restart and the No-Double-Counting Rule

Suppose `batchId=B42` has 1,000,000 keys. The first run writes 700,000 keys and a worker fails. On restart, readers may re-read some items or rerun a partition; final output must still hold **1,000,000 unique keys with exact values**.

```mermaid
sequenceDiagram
    participant M as Manager
    participant W as Worker
    participant D as Business DB
    participant J as JobRepository
    participant R as Reconciliation
    M->>W: Chunk K1..K100
    W->>D: Commit K1..K100
    D-->>W: Commit OK
    Note over W,M: Lost reply / Worker crash
    M->>W: Redelivery K1..K100
    W->>D: Write same business keys
    D-->>W: Idempotent: preserve accurate result
    W-->>M: Completion reply
    M->>J: Update execution metadata
    R->>D: Count distinct keys and compare values
    R-->>M: MATCHED or MISMATCH
```

**Choose business-scoped idempotency keys**, such as `batchId + transactionId + operationType` if each operation in the batch produces a single outcome. Never use `JobExecutionId` alone, because restarting a `JobInstance` generates a new execution ID and would break deduplication.

### Post-retry outcome matrix

| Symptom | What to check | Action |
|---|---|---|
| Counts match and total matches | Missing and extra keys cancel each other out | Run two-way anti-joins and key-level diff |
| Extra count after redelivery | Duplicate business keys or broken idempotency | Block duplicate writes, locate affected items, remediate data |
| Missing count while partition still `STARTED` | Worker/manager may still be active | Wait for terminal state; do not jump to conclusions |
| Missing count while job is `COMPLETED` | Unexpected filtering/skipping or missed input | Inspect reason codes, reader ranges, and checkpoints |
| Matching count, mismatched amounts | Transform, rounding, currency, or rule-version bug | Diff by key and version; re-verify business rules |
| Sink has data while metadata failed | Commit and metadata/reply were not atomic | Do not wipe output and immediately rerun; inspect and recover idempotently |

## 9. Organizing Reconciliation as an Independent Operational Step

Maintain **dedicated reconciliation states** rather than relying solely on Spring Batch execution status:

```text
PENDING -> RUNNING -> MATCHED
                   -> MISMATCH -> INVESTIGATING -> RESOLVED -> MATCHED
                   -> INCONCLUSIVE -> RUNNING
```

- `PENDING`: job or target data has not met preconditions to start reconciliation.
- `RUNNING`: actively verifying against the locked snapshot and rule version.
- `MATCHED`: all mandatory checks passed with zero unapproved exceptions.
- `MISMATCH`: proven data discrepancy requiring remediation.
- `INCONCLUSIVE`: insufficient evidence yet, e.g., downstream sink lag.
- `INVESTIGATING` / `RESOLVED`: application-defined discrepancy-handling workflow states.

These are **application-defined business states**, not standard Spring Batch `BatchStatus` values.

### 9.1. Reconciliation evidence table

```sql
CREATE TABLE batch_reconciliation (
    batch_id            TEXT PRIMARY KEY,
    job_instance_id     BIGINT,
    latest_execution_id BIGINT,
    snapshot_id         TEXT NOT NULL,
    rule_version        INTEGER NOT NULL,
    expected_count      BIGINT,
    actual_count        BIGINT,
    expected_total      NUMERIC(28,2),
    actual_total        NUMERIC(28,2),
    missing_count       BIGINT,
    extra_count         BIGINT,
    mismatched_count    BIGINT,
    state               TEXT NOT NULL,
    checked_at          TIMESTAMPTZ,
    evidence_uri        TEXT
);
```

`evidence_uri` should point to an access-controlled report listing **protected business keys**—never expose national IDs, emails, or personal data in shared metrics or dashboards. Populate expected/actual columns only after binding the exact snapshot and rule set.

### 9.2. Decoupling the reconciliation scheduler from chunk processing

You can hook `JobExecutionListener.afterJob` to emit a reconciliation trigger, but avoid running a multi-million-row scan directly inside the listener as if it shared a transaction with the whole job. Listeners can re-fire or fail at the boundary between job completion and recording reconciliation state.

A more resilient architecture:

```mermaid
flowchart LR
    BJ[Spring Batch Job] --> JR[(JobRepository)]
    JR --> SC[Reconciliation scheduler / coordinator]
    CT[(Source snapshot + manifest)] --> SC
    OUT[(Business sink)] --> SC
    SC --> RES[(Reconciliation record)]
    RES --> G{Checks pass?}
    G -->|MATCHED| PUB[Release downstream data]
    G -->|MISMATCH| INC[Incident + discrepancy remediation]
    G -->|INCONCLUSIVE| RET[Wait for watermark / re-check]
    RET --> SC
```

The coordinator picks up jobs or batches with stabilized outputs, executes **idempotent** reconciliation keyed by `batchId + snapshotId + ruleVersion`, and persists evidence. A periodic sweep can catch unreconciled jobs if a listener signal is dropped. Only allow publishing reports, closing books, or triggering downstream steps once business criteria pass.

### 9.3. Coordinator pseudocode example

```java
void reconcileBatch(BatchScope scope) {
    // BatchScope: batchId, snapshotId, ruleVersion, cutoff, expectedSinkWatermark.
    JobState job = jobRepositoryView.readLogicalBatchState(scope.batchId());
    if (!job.isTerminalAndEligibleForReconciliation()) {
        reconciliationStore.markPending(scope);
        return;
    }

    if (!sinkWatermarkService.hasReached(scope.expectedSinkWatermark())) {
        reconciliationStore.markInconclusive(scope, "SINK_LAG");
        return;
    }

    // A lease/idempotent claim stops two coordinators from checking the same scope.
    if (!reconciliationStore.tryClaim(scope)) {
        return;
    }

    ControlTotals expected = manifestRepository.read(scope);
    ControlTotals actual = sinkRepository.aggregate(scope);
    KeyDifferences differences = diffService.compareExactKeys(scope);

    ReconciliationEvidence evidence =
            decisionService.evaluate(expected, actual, differences);
    reconciliationStore.complete(scope, evidence);
}
```

This is **architectural pseudocode**; these interfaces are not built-in Spring Batch APIs. Atomicity between `tryClaim`, `complete`, and coordinator crash recovery must use proper transactions and lease timeouts. If a job can finish `COMPLETED` while the business sink is still eventually consistent, wait for the **sink watermark** instead of guessing with fixed sleeps.

## 10. Daily Reconciliation Runbook

### Phase A — Before running the job

1. Lock `batchId`, cutoff, timezone, snapshot, and transformation rule version.
2. Generate the input manifest with counts, control totals, partition bounds, and rule version.
3. Verify the source contains no unexpected duplicate keys; check permissions and manifest availability.
4. Attach `batchId` as a stable business identifier across logs/metadata; configure retries, skips, idempotent writers, and transaction boundaries.

### Phase B — During processing

Monitor step status, `readCount`, `writeCount`, `filterCount`, skip counts, `rollbackCount`, throughput, active partitions, queue backlogs, and DB connection pools. Log error records using **reason code + protected business key**, never copying raw PII into logs.

With remote chunking, monitor unacknowledged requests, redeliveries, and DLQs; with remote partitioning, track per-partition progress without double-counting partition retries.

### Phase C — After job completion

1. Confirm all steps/executions reached valid terminal states and no background job is still mutating data.
2. Wait for the sink watermark/snapshot or equivalent consistency guarantee.
3. Run count and control-total checks per batch and partition.
4. Compute missing, extra, exclusion-overlap, and value-mismatch discrepancies by **exact key**.
5. Classify all skips/filters; verify only authorized exceptions exist.
6. Persist outcomes, evidence, rule version, check timestamp, and approver or automated sign-off per policy.
7. Unlock downstream dependent steps only on `MATCHED`; on `MISMATCH`, alert and open an investigation.

### Phase D — When a mismatch is detected

Do not wipe the target table or blindly rerun the whole job. Determine:

- Is the discrepancy in the **source set**, reader, processor/filter, writer, or downstream sink?
- Were there late-arriving records, snapshot/cutoff drift, missing partition ranges, or overlapping slices?
- Was there post-commit redelivery, delayed metadata persistence, or retries using unstable keys?
- Is the mismatch **true data corruption** or simply the sink lagging behind its watermark?
- Did non-DB external side effects occur that need inspection or compensation?

Once root cause is confirmed, choose **valid restart**, idempotent replay for missing items, approved data correction, or a separate adjustment entry. Audit every remediation action, then **re-run all mandatory reconciliation checks**, not just "counts now match."

## 11. Operational Example: Settling 8 Million Transactions

A data team processes 8,000,000 transactions for business day D using remote partitioning; each eligible transaction produces one settlement record. The locked snapshot contains:

| Snapshot metric | Illustrative value |
|---|---:|
| Unique input keys | 8,000,000 |
| Validly filtered (cancelled before cutoff) | 20,000 |
| Approved skips | 500 |
| Expected outputs | 7,979,500 |

After workers finish, the target table holds **7,979,500 rows**. By count alone it looks matched. Yet key-level reconciliation detects:

- 3 valid transactions **missing** outputs.
- 3 outputs **not belonging to the snapshot** (assigned to the wrong batch).
- 2 transactions with `actual_amount` differing from `expected_amount`.

This is a **MISMATCH** despite matching total row counts. First preserve the snapshot and report the discrepancy; inspect logs/partitions and fix those exact 8 cases under approved authorization. Also check for a shared root cause if the errors are related. Post-remediation, re-run every check: counts, key sets, value mismatches, approved exceptions, and totals.

### Difference between restart and reconciliation

`JobOperator.restart(...)` or equivalent restart mechanisms recover Batch work using metadata and `ExecutionContext`; it has no idea 3 foreign outputs sit in the target table. Conversely, reconciliation detects bad data but cannot unilaterally decide which business remediation is safe. Both **restart** and **reconciliation** require clear contracts and proper operational authority.

## 12. Optimizing Reconciliation for High-Volume Data

Full reconciliation can consume heavy CPU, I/O, and connection pool capacity. Running full-table diffs concurrently with multi-step/worker writes can contend with the active job itself.

### Optimization approaches

- **Partition-aware verification:** reconcile per partition key or key range, then aggregate; still verify full range coverage and zero overlap.
- **Targeted indexes:** e.g., `(batch_id, work_key)` on source and target; verify query plans under realistic load.
- **Incremental control totals:** maintain manifest/result totals via committed transactions or events, never treating un-idempotent retry counters as truth.
- **Streaming/keyset-paged diffs:** fetch missing/extra keys page by page instead of materializing millions of keys in RAM.
- **Timing optimization:** run heavy checks after write bursts subside, or use read replicas if consistency/watermarks allow.
- **Tiered checks:** counts/sums first, then key/value diffs; for critical data, never skip exact diffs just because totals agree.
- **Skew and health metrics:** track reconciliation runtime, mismatch counts, retry rates, sink lag, and partition completion pace to forecast SLAs.

### What NOT to optimize away

Never replace full-key reconciliation with **sampling** on workflows requiring completeness or financial accuracy; sampling only catches defects probabilistically. Never use a single aggregate hash as sole proof, since hash collisions, canonicalization bugs, and symmetric offsets hide errors. Never put business keys into Prometheus labels, which explodes cardinality and risks leaking personally identifiable correlations.

## 13. Alerting, SLOs, and Audit Evidence

A job can process rapidly while reconciliation misses the SLA. Monitor **time-to-trusted-data** as well.

| Operational metric | Meaning |
|---|---|
| `batch_reconciliation_state` | Reconciliation state by job type/batch class |
| `reconciliation_duration_seconds` | Elapsed time from reconciliation start to conclusion |
| `reconciliation_missing_count` | Unexplained missing inputs |
| `reconciliation_extra_count` | Outputs outside the locked snapshot |
| `reconciliation_value_mismatch_count` | Keys with mismatched values |
| `reconciliation_unapproved_skip_count` | Unapproved skips |
| `batch_end_to_reconciled_seconds` | Lag from job completion until data is certified ready |
| `downstream_sink_lag_seconds` | Lag prolonging `INCONCLUSIVE` status |

**Illustrative** threshold example (tune to your actual SLOs): settlement results are released only when `missing=extra=valueMismatch=unapprovedSkip=0`, all control totals match, and reconciliation reaches `MATCHED` before 06:00 business time. If overdue, alert the responsible owner rather than auto-promoting `INCONCLUSIVE` to `MATCHED`.

Audit records should preserve snapshot scope, rule version, query/engine version, timestamps, error counts, ACL-protected evidence paths, and disposition decisions. Restrict PII in logs, metrics, and evidence; detailed key lists require strict access controls and proper retention.

## 14. Testing Your Reconciliation Strategy

A meaningful test suite **deliberately injects discrepancies** that naive checks miss:

| Scenario | Expected outcome |
|---|---|
| 1,000 input keys, exact 1,000 output keys and matching values | `MATCHED` |
| Output misses one key and adds one extra key (same count) | `MISMATCH` via key-set check |
| Count and key set match, yet two keys have opposite amount errors | `MISMATCH` via value diff |
| One key appears in both output and approved exceptions | `MISMATCH` via overlap check |
| Unapproved skip present | `MISMATCH` requiring root-cause remediation |
| Worker dies after commit, before reply, and chunk redelivers | Zero duplicates or corrupted side effects |
| Adjacent partitions have overlapping or gapped bounds | Caught by partition-coverage reconciliation |
| Job restarts across multiple `JobExecution` attempts | Counted by business key, zero attempt double-counting |
| Eventually consistent sink has not reached watermark | `INCONCLUSIVE`, re-checked once evidence arrives |
| One transaction generates 3 ledger lines | Verifies exact line counts and per-transaction balance |
| Reader runs while source receives late records | Compares strictly against locked snapshot/cutoff |
| Bulk reconciliation runs on high volume | Does not exhaust connection pools or breach SLA |

In test environments, seed a small dataset with independently precomputed expected outputs, then inject crashes/retries between commit and reply. Merely asserting reconciliation code executes without throwing exceptions does not prove it **catches bad data**.

## 15. Operator Checklist

- [ ] `batchId`, cutoff, snapshot, and rule version are locked and reproducible.
- [ ] Business key and input/output cardinality (1:1, 1:N, or N:1) are defined.
- [ ] Input manifest includes clear control totals and partition boundaries.
- [ ] Filters/skips record business keys, reason codes, and approval policy.
- [ ] Writers or targets enforce idempotency and duplicate prevention.
- [ ] `StepExecution` counters are used for diagnostics, never as a substitute for sink evidence.
- [ ] Retries, restarts, remote chunk replies, and non-transactional side effects are accounted for.
- [ ] Missing, extra, overlapping, duplicate, and value-mismatch checks run by key.
- [ ] Sink watermark/consistency is verified before concluding.
- [ ] Reconciliation outputs carry explicit state, evidence, alerts, and idempotent re-run support.
- [ ] Downstream data release is gated on mandatory control checks passing.
- [ ] Reconciliation performance is benchmarked and detailed reports have access control.

## 16. Self-Check Questions

**Question 1.** A job shows `BatchStatus.COMPLETED`, `readCount=100000`, `writeCount=100000`. Can you declare the data reconciled?

*Hint:* No. You must compare the exact source snapshot against target data by business key, control totals, transformation rules, and approved exceptions.

**Question 2.** Source and target row counts both equal 1,000, and monetary totals match. What can still be wrong?

*Hint:* One valid key missing and one wrong key added; two transactions with offsetting amount errors; output assigned to the wrong batch; duplicate writes under different keys. Run key-level and value diffs.

**Question 3.** Why can summing `writeCount` across all `StepExecution`s over restarts be wrong?

*Hint:* Items or partitions may be re-read, reprocessed, or retried; a new `JobExecution` does not represent new business input. Deduplicate by business identity.

**Question 4.** If the sink is an external service returning responses minutes later, can you reconcile immediately when the Spring Batch step ends?

*Hint:* Only if you have proof the sink committed and can read consistent state. Otherwise mark `INCONCLUSIVE`, wait for watermark/receipts, and re-check.

**Question 5.** When one transaction produces 3 ledger rows, is `sourceRows=outputRows` valid?

*Hint:* No. Reconcile using the defined cardinality and accounting invariants—for instance, each required leg type exists and signed amounts balance per transaction.

## Conclusion

Input-output reconciliation is the **business correctness gate** when scaling Spring Batch: data may execute across threads, partitions, or workers and undergo retries/restarts, yet final results must match the **same snapshot, same business keys, and same rule version**. Use Batch metadata to observe execution; use source manifests and target outputs to prove completeness, uniqueness, and accuracy. A runbook featuring `MATCHED`/`MISMATCH`/`INCONCLUSIVE` states, key-level diffs, and structured discrepancy handling lets you scale massive workloads without sacrificing data correctness.

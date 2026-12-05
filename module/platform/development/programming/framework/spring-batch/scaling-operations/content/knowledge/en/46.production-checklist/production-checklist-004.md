# Partition Coverage Verified

## 1. Goal of the Pre-Production Check

When scaling **SPRING_BATCH_SCALING_OPERATIONS** with local or remote partitioning, Spring Batch assigns multiple data ranges to workers executing concurrently. **Partition coverage** means proving that the entire scoped dataset of a batch run has been partitioned accurately and that no record is skipped or assigned to multiple partitions unintentionally.

This is a critical pre-production quality gate, especially when datasets are large, retries/restarts occur, and `gridSize`, thread counts, worker counts, or data distribution strategies are tuned for resources. A job reporting `COMPLETED` or all workers returning success **is not enough** to prove coverage if range splitting was flawed from the start.

A valid check must answer three distinct questions:

1. **Range coverage:** do the partitions cover the entire assigned key space or data window without unexpected gaps or overlaps?
2. **Record coverage:** does every *eligible* record in the same fixed input dataset belong to **exactly one** partition?
3. **Outcome coverage:** after retries/restarts, does every such record reach a durable final business status (processed, or skipped for an approved reason)?

Evidence is required for all three. Checking only partition count or `readCount` does not solve the full problem.

## 2. Clearly Define the Dataset and Invariants

Let:

- `E`: the set of **unique business keys** of eligible records in the run, under a fixed snapshot/window and filter predicate;
- `P₀, P₁, …, Pₙ₋₁`: the set of keys assigned to each partition using *the exact predicate the reader actually executes*;
- `O`: the set of keys with a durable final outcome per business rules, such as `COMPLETED` or `SKIPPED_APPROVED`;
- `F`: the set of keys with unresolved failures or no final outcome yet.

The sufficient condition to confirm coverage by design is:

`
For all k in E: count({ i | k in Pᵢ }) = 1
`

In other words, `E = ⋃ (E ∩ Pᵢ)`, and any two sets `E ∩ Pᵢ` and `E ∩ Pⱼ` are disjoint whenever `i ≠ j`. Before publishing output, you must also reconcile `E = O` subject to allowed skip policies; `F` must be empty or handled under explicit release rules.

**Beware of raw counts:** `SUM(readCount) = COUNT(E)` can still hold when one key is read twice and another is missed. `readCount` can also differ from the final record set due to filtering, skips, rollbacks, retries, restarts, or mutating source data. Always compare **key sets** and commit states, using counts only as supporting indicators.

## 3. Lock the "Partitioning Contract" Before Running

Before release, document a fixed, testable, reproducible specification:

| Component | Question to Answer | Example |
| --- | --- | --- |
| Data scope | Which set is eligible? Are there tenant, batch ID, cutoff, status, or soft-delete filters? | `batch_id = :batchId AND eligible = true` |
| Identifying key | Which key is unique? Can `NULL` or duplicate records exist? | `(tenant_id, order_id)` |
| Partitioning algorithm | Range, hash, time-window, or business key? What is the routing rule? | `start_id <= id < end_id` |
| Boundaries | How are start and end endpoints included/excluded? | Half-open interval `[start, end)` |
| Partition count | What determines partition count and the stable naming list? | Fixed `gridSize=8` within the same job instance |
| Reader | What exact predicate does the actual reader execute? | Parameters read from `StepExecutionContext` |
| Recoverability | Which snapshot, algorithm, and partition identity are reused on retry/restart? | Persisted bounds and `batch_id` for the run |
| Outcome | At which commit boundary is "processed" confirmed? | Outcome record with unique key in DB |

Distinguish `gridSize` from worker count or concurrent task count: `gridSize` is a configuration hint suggesting how many partitions the partitioner creates; actual concurrency depends on the manager, executor, remote workers, and resources. Coverage checks apply to the number of partitions **actually created**.

## 4. Verifying Range Partitioning

### 4.1. Standard Boundaries: Half-Open `[start, end)`

Suppose a data snapshot has IDs ranging from `1000` (inclusive) to `1020` (exclusive) and is split into 4 partitions:

| Partition | SQL Predicate | Integer IDs Covered |
| --- | --- | --- |
| `p0` | `id >= 1000 AND id < 1005` | 1000–1004 |
| `p1` | `id >= 1005 AND id < 1010` | 1005–1009 |
| `p2` | `id >= 1010 AND id < 1015` | 1010–1014 |
| `p3` | `id >= 1015 AND id < 1020` | 1015–1019 |

All four intervals cover `[1000, 1020)` exactly; every ID belongs in one place. If real keys have gaps (e.g., missing IDs 1006–1009), those are **valid sparse data gaps**, not automatically a coverage hole.

Common bugs:

- Using inclusive `BETWEEN start AND end` with adjacent boundaries, causing boundary IDs to appear twice.
- Computing `end` via integer division and forgetting the remainder, leaving trailing IDs outside every partition.
- Using `id > start` instead of `id >= start`, silently dropping records at the lower bound.
- Using `MAX(id)` as the upper bound while the reader filters `id < end`, dropping the record with the maximum ID.
- Fixing bounds from `MIN/MAX` while the source continues receiving new eligible records during the job; expected keys and worker-observed keys diverge.

### 4.2. Java Example: Generating Non-Overlapping, Gap-Free Ranges

The code below illustrates a `Partitioner` using half-open boundaries, partition count derived from `gridSize`, and `BigInteger` arithmetic to avoid overflow when subtracting large `long` values. This is a bounds-generation template that must be integrated with your reader, manager step, and snapshot persistence:

```java
import java.math.BigInteger;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {
    private final long startInclusive;
    private final long endExclusive;

    public IdRangePartitioner(long startInclusive, long endExclusive) {
        if (startInclusive >= endExclusive) {
            throw new IllegalArgumentException("Invalid [start, end) range");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        BigInteger lower = BigInteger.valueOf(startInclusive);
        BigInteger span = BigInteger.valueOf(endExclusive).subtract(lower);
        BigInteger requested = BigInteger.valueOf(gridSize);

        // Do not create empty [x, x) partitions when gridSize > available IDs.
        int count = span.compareTo(requested) < 0
                ? span.intValueExact()
                : gridSize;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            BigInteger fromOffset = span.multiply(BigInteger.valueOf(i))
                    .divide(BigInteger.valueOf(count));
            BigInteger toOffset = span.multiply(BigInteger.valueOf(i + 1L))
                    .divide(BigInteger.valueOf(count));

            long from = lower.add(fromOffset).longValueExact();
            long to = lower.add(toOffset).longValueExact();

            ExecutionContext context = new ExecutionContext();
            context.putLong("startIdInclusive", from);
            context.putLong("endIdExclusive", to);

            result.put(String.format("range-%05d", i), context);
        }
        return result;
    }
}
```

**Every** worker's reader must actually use the bounds passed to that partition:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE batch_id = :batchId
  AND eligible = TRUE
  AND order_id >= :startIdInclusive
  AND order_id <  :endIdExclusive
ORDER BY order_id;
```

With a `@StepScope` reader, bind `startIdInclusive` and `endIdExclusive` from the **worker step's** `stepExecutionContext`. Each worker needs its own reader/state if the reader is stateful. Keep key names, data types, filters, and `batchId` resolution identical across the manager, workers, and verification queries.

**Limitations of this template:** the upper bound `endExclusive` must fit in a `long`; if keys can reach `Long.MAX_VALUE`, use a different endpoint convention or interval representation. When the input window is empty, decide explicitly whether the job should complete as a `no-op` or fail as misconfigured; the constructor above intentionally rejects empty intervals. For time-based routing, composite keys, or heavily skewed distributions, choose an appropriate partitioner instead of blindly copying this ID-range template.

### 4.3. Proof of Range Coverage

For intervals sorted by `start_i`:

1. `start₀ = windowStart`.
2. `end_i = start_(i+1)` for every pair of consecutive intervals.
3. `end_(n-1) = windowEnd`.
4. `start_i < end_i`, partition names are unique, and actual executed bounds match the bounds stored in `ExecutionContext`.

These four conditions prove the **intervals** are contiguous, non-overlapping, and cover the full window. Next, verify that the reader query applies the exact `[start, end)` rule and all business filter predicates.

## 5. Hash, Time-Window, or Business-Key Partitioning

### 5.1. Hash Partitioning

Given a stable `businessKey` and `N` partitions, define an explicit ownership function:

```text
owner(businessKey) = floorMod(stableHash(canonicalKey), N)
```

Ensure every record with a valid key hashes to **exactly one** value in `0..N-1`, and all workers share the same key canonicalization, hash function, and `N`. Different keys landing in the same partition is normal. `Math.abs(hash) % N` is unsafe for the minimum signed integer because `abs` can overflow. Changing `N` during a restart can reassign keys to different owners; if resizing is needed, define a stable migration strategy or re-partition and reconcile everything.

If operations for the same account must stay ordered, hashing `accountId` to one partition only handles *routing*; the worker must still preserve ordering and control concurrent execution internally.

### 5.2. Time-Window Partitioning

Standardize timezone, precision, and half-open boundaries (e.g., `event_time >= startTs AND event_time < endTs`). Test boundaries at millisecond/microsecond precision, midnight rollovers, daylight saving transitions if applicable, late-arriving events, and `NULL` timestamps. If the window uses `created_at` while new rows are still inserted into the source, establish a cutoff or snapshot so the scoped dataset stays invariant across workers.

### 5.3. Composite Keys, Skew, and NULL Values

If IDs are only unique **within each tenant**, the coverage key must be `(tenant_id, id)`; checking `id` alone yields false reconciliation results. Range predicates typically miss `NULL` values; either exclude them from `E` under a documented rule, route them to a dedicated partition, or remediate bad data beforehand. Measure skew: one partition holding 90% of rows while others sit nearly empty may still have valid coverage, but scales poorly and risks timeouts.

## 6. Reconciling Against Real Data

Suppose the system has a locked input table `eligible_orders(batch_id, order_id, ...)` with unique `(batch_id, order_id)`, an actual bounds log table `partition_bounds(batch_id, partition_name, start_id, end_id)`, and an outcome table `processing_outcomes(batch_id, order_id, status, ...)`. Both `partition_bounds` and `processing_outcomes` are **illustrative verification tables**, not default Spring Batch metadata tables. You can extract bounds from `ExecutionContext` into dedicated verification tables.

### 6.1. Verify Every Record Belongs to Exactly One Partition

```sql
SELECT
    e.order_id,
    COUNT(p.partition_name) AS matched_partitions
FROM eligible_orders e
LEFT JOIN partition_bounds p
       ON p.batch_id = e.batch_id
      AND e.order_id >= p.start_id
      AND e.order_id <  p.end_id
WHERE e.batch_id = :batchId
GROUP BY e.order_id
HAVING COUNT(p.partition_name) <> 1;
```

The result must be **0 rows**. `matched_partitions = 0` indicates an orphaned record belonging to no partition; `> 1` indicates overlapping partitions for that key. This protects coverage **at the actual record level**, even with sparse ID gaps. However, to prove the entire expected range contains no gaps or overlaps at currently unpopulated IDs, also verify bound continuity per Section 4.3.

### 6.2. Verify Boundaries and Validity of Each Partition

```sql
-- Example SQL using the LAG window function (adjust syntax for your RDBMS).
WITH ordered AS (
    SELECT
        partition_name,
        start_id,
        end_id,
        LAG(end_id) OVER (ORDER BY start_id, partition_name) AS prev_end
    FROM partition_bounds
    WHERE batch_id = :batchId
)
SELECT
    partition_name, start_id, end_id, prev_end,
    CASE
        WHEN start_id >= end_id THEN 'INVALID_RANGE'
        WHEN prev_end < start_id THEN 'GAP'
        WHEN prev_end > start_id THEN 'OVERLAP'
        ELSE 'CHECK_WINDOW_ENDPOINTS'
    END AS issue
FROM ordered
WHERE start_id >= end_id
   OR prev_end <> start_id;
```

In addition to 0 rows from this query, verify **`MIN(start_id) = windowStart`**, **`MAX(end_id) = windowEnd`**, no duplicate partition names, and actual partition count matching the locked count. When the bounds table is empty, `MIN/MAX` evaluate to `NULL`, which must be treated as a failure when data is expected. Because this query only compares adjacent intervals, combine it with the check in Section 6.1 and configuration inspection whenever boundaries or ordering look unusual.

### 6.3. Verify Completeness of Committed Outcomes

If business rules require every record to reach `COMPLETED` or `SKIPPED_APPROVED`:

```sql
-- Keys without an accepted final outcome.
SELECT e.order_id
FROM eligible_orders e
LEFT JOIN processing_outcomes o
       ON o.batch_id = e.batch_id
      AND o.order_id = e.order_id
      AND o.status IN ('COMPLETED', 'SKIPPED_APPROVED')
WHERE e.batch_id = :batchId
  AND o.order_id IS NULL;
```

This query must return **0 rows** before publishing batch outputs. Also verify that `processing_outcomes` contains no keys outside `E` and no conflicting final outcomes for the same key. A `UNIQUE(batch_id, order_id)` constraint paired with idempotent writes prevents duplicates at the database layer. If skipping is allowed, persist skip reasons and explicit approval rules; `skipCount` in metadata alone does not prove the right set of records was handled.

**Metrics to distinguish:** partitioning coverage (`each key assigned exactly once`) differs from outcome coverage (`each key has a valid final outcome`). A partition may receive the exact right keys while its worker fails; partitioning was right, yet the data-completion production gate still fails.

## 7. Restarts, Retries, and Spring Batch Metadata

Spring Batch uses `JobRepository`, `JobExecution`, `StepExecution`, and `ExecutionContext` to track run state and support restarts. In partitioning, the manager passes contexts to worker steps keyed by partition identity; one partition finishing does not mean all partitions are done.

Before production, verify:

- **Partition names stay stable across restarts.** When restarting the same job instance, do not generate random names or change naming logic so old partitions no longer match metadata. Depending on configuration, the manager uses prior step statuses to choose which partitions to re-run.
- **Keep the same input dataset.** If `MIN/MAX`, cutoffs, filters, or `gridSize` are recomputed over mutating data, old and new partitions can overlap or miss rows; persist config and snapshot bounds per job instance, or define an explicit re-partitioning procedure.
- **Reader state independence.** Workers need isolated reader/stream state; if sharing any bean with mutable state, verify thread safety. A reader with a wrong predicate breaks coverage even when `Partitioner` splits accurately.
- **Commits and idempotency.** Re-running a partition can reprocess earlier chunks; writers need business keys, constraints, or upserts. API/broker side effects require idempotency keys, outboxes, or separate reconciliation because DB transaction rollbacks do not undo external effects.
- **Stops, failures, and completion.** Inspect `FAILED`, `STOPPED`, and `COMPLETED` statuses across all worker steps and job flow transitions. Never treat the last worker reporting completion as proof that all data finished.

For remote partitioning, correlate task assignments, attempts, job instances, and worker statuses to detect unresponsive, reassigned, or double-run partitions. Allowing work reassignment demands safe handling if a partition runs multiple times; a "dispatched successfully" metric does not confirm commit.

## 8. Pre-Release Coverage Test Suite

| Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Start/end boundaries | Keys at `windowStart`, `windowEnd - 1`, and split points | Each key belongs to exactly 1 partition; key at `windowEnd` excluded per contract |
| Remainder division | Available key count not divisible by `N` | Trailing remainder is not dropped; zero gaps or overlaps |
| Small window | Fewer IDs than `gridSize`, or empty eligible set | No unintended inverted/empty ranges; explicit no-op handling |
| Sparse IDs | Many missing IDs, empty partitions | Eligible-set reconciliation still passes; empty partition not mistaken for data loss |
| Boundary values | Negative IDs, values near `long` limits, `NULL` keys | No integer overflow; no valid records missed |
| Data skew | 1 partition holds most records | Coverage intact; runtime/resources still meet SLO |
| Retry and rollback | Writer fails mid-way; chunk rolls back | Recovery introduces no duplicates or gaps |
| Crash/restart | Kill manager/worker mid-run and restart | Only needed work re-runs; final outcome set is complete |
| Duplicate worker delivery | Simulate partition reassignment / replay | Idempotent, zero double side effects |
| Mutating source | Inserts/updates while job is running | Snapshot/cutoff preserves the job's eligible set |
| Concurrency changes | Vary pool sizes, I/O latency, worker counts | Coverage and outputs invariant to completion order |
| Partition config change | Attempt changing `gridSize` or hash algorithm on restart | Blocked or routed through safe re-partition/reconciliation procedure |

Run at least one large-dataset test with skewed distribution, inject faults at commit boundaries, and measure throughput, retries, and the slowest partition. This validates correctness while exposing real scaling bottlenecks.

## 9. Production Acceptance Checklist

Mark an item **PASS** only with reproducible evidence—never based on "a test run looked fine".

- [ ] **Dataset locked:** `batchId`/snapshot/cutoff, filters, timezone, and unique key are explicitly documented.
- [ ] **Valid Partitioner:** bounds or owner function verified; full coverage, zero overlaps, explicit rules for `NULL` and numeric limits.
- [ ] **Reader matches Partitioner:** predicates, inclusive/exclusive bounds, and context parameters match the locked contract.
- [ ] **Every key assigned to one partition:** query/test equivalent to Section 6.1 returns 0 errors.
- [ ] **Ranges span the full window:** for range splits, start bound, end bound, adjacent pairs, and invalid ranges are verified.
- [ ] **Reasonable resource distribution:** partition count, parallelism, and skew measured; no straggler worker exceeds acceptable operational limits.
- [ ] **Stable restarts:** partition identities, count/split logic, reader state, and dataset are reused or safely re-partitioned.
- [ ] **Duplicate-safe writer:** DB results and out-of-transaction side effects use proper idempotency/reconciliation.
- [ ] **Provable completion:** `COMPLETED`/approved-skip outcome set checked; zero missing/unexpected/duplicate keys and no lingering worker errors.
- [ ] **Real faults tested:** crashes, retries, worker redeploys, and concurrency changes preserve coverage invariants.
- [ ] **Observability in place:** dashboards/alerts track `FAILED`/`STOPPED` partitions, stale pending work, progress, missing/duplicate keys, and input/outcome drift.
- [ ] **Audit evidence stored:** split parameters, snapshot timestamp, coverage query results, step statuses, test runs, and approver sign-off saved.

Example release sign-off record:

```text
Job: orderProcessingJob
Job instance / business batch: <stable-id>
Snapshot / cutoff: <timestamp-or-snapshot-id>
Expected eligible keys: <count>
Partition strategy: range [startInclusive, endExclusive)
Partition names and bounds: <audit location>
Expected partitions / actual partitions: <n> / <n>
Gap / overlap count: 0 / 0
Keys assigned to 0 or >1 partitions: 0
Missing / unexpected / duplicate outcome keys: 0 / 0 / 0
Allowed skipped keys: <count, reasons and approval>
All required worker steps: COMPLETED
Crash/restart test: PASS
Production coverage gate: PASS / FAIL
```

If any coverage, output, or restart check fails, **do not mark the checklist complete**. Record affected keys, involved partitions, execution state, and recovery decision, then re-run reconciliation after fixing the bug.

## 10. Post-Deployment Monitoring

In operations, dashboards should link `jobInstanceId`/`jobExecutionId`, partition names, bounds, and per-worker metrics. Monitor at minimum: expected eligible keys, keys with outcomes, keys with 0 or >1 owners, completed/failed partitions, `read/write/skip/rollback`, per-partition latency, and backlog depth. Metrics across multiple `JobExecution` restarts must be aggregated by **business key and committed status**—avoid summing `readCount` across attempts and mistaking it for unique items.

Any mismatch metric or worker failure should allow drilling down into **specific keys**, not just raising a count alert. Whenever splitting algorithms, partition counts, schemas, or filters change, re-run coverage verification and retain the evidence as part of the deployment change.

**Conclusion criterion:** the "Partition coverage verified" item reaches `PASS` only when you have proven that the eligible dataset is assigned exactly once per contract, all final outcomes reconcile after commits/restarts, and partition boundaries hold under real production configuration.

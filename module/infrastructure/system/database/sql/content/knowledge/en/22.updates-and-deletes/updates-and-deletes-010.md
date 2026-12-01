# Batched UPDATE or DELETE with Deterministic Ordering and Continuation Conditions in SQL

When a table holds only dozens of rows, a single `UPDATE` or `DELETE` finishes almost instantly. Yet on tables with millions or billions of rows, modifying or deleting every eligible row in **one giant transaction** causes severe issues: holding locks too long, generating massive WAL/transaction logs, spiking latency for other queries, straining replication, triggering deadlocks, or making pausing and resuming nearly impossible.

The standard solution is **batched processing** (*batched UPDATE/DELETE*): each iteration selects a bounded number of rows, modifies just those rows, ends the transaction, and continues with the rest. Still, batching is not merely slapping `LIMIT 1000` onto a statement. To get correct results, you must define **selection ordering**, **continuation conditions**, **concurrency handling**, and **stopping criteria**.

An example:

~~~text
Table has 8 requests to process
  Batch 1: claim up to 3 unprocessed requests
  Batch 2: claim up to 3 next requests
  Batch 3: claim the remaining 2 requests
  Done: no requests match the condition anymore
~~~

In another problem, purging old logs:

~~~text
Condition: delete records before 2026-10-01 and not flagged for audit hold
  Batch 1: delete up to 3 oldest records
  Batch 2: delete up to 3 oldest remaining records
  ...
  Done: no eligible records remain to delete
~~~

This lesson belongs to the **Updates and Deletes** chapter of Database SQL. We practice primarily on **PostgreSQL**, while also explaining MySQL's `UPDATE ... ORDER BY ... LIMIT`, SQL Server's `TOP` and `OUTPUT`, Oracle's `ROWID`/row-limiting approaches, and SQLite's differences. The most important skill is not memorizing one query, but building a workflow that **skips nothing, avoids accidental double-processing, keeps lock durations short, and recovers cleanly from failures**.

## 1. What Does "Batched" Mean?

In this lesson, **one batch** is a set of at most `N` rows selected for **one processing iteration**. Each iteration typically includes:

1. Identify the remaining eligible rows;
2. Select **at most `N` rows** using explicit ordering criteria;
3. `UPDATE` or `DELETE` strictly the selected rows;
4. Record actually affected row counts and continuation state;
5. `COMMIT` or `ROLLBACK` the current iteration;
6. Continue unless the stopping condition is met.

Visual flow:

~~~mermaid
flowchart TD
    A["Start: lock down scope and predicates"] --> B["Select up to N rows\nwith stable ordering"]
    B --> C["UPDATE / DELETE\nin same transaction"]
    C --> D{"Iteration succeeded?"}
    D -->|"No"| E["ROLLBACK, log error,\nretry per policy"]
    D -->|"Yes"| F["COMMIT and record progress"]
    F --> G{"More work left?"}
    G -->|"Yes"| B
    G -->|"No"| H["Finish and reconcile"]
    E --> B
~~~

**Key distinctions:**

- `LIMIT`/`TOP` bounds **candidate rows or affected rows**, depending on DBMS syntax.
- `ORDER BY` in the selection step defines **which rows get prioritized into the batch**.
- `WHERE` defines **which rows remain eligible for processing**.
- **Continuation conditions** govern whether to keep looping after an iteration, which cursor to track, and when to stop.

No single `UPDATE ... LIMIT ... ORDER BY ...` syntax runs verbatim across all DBMSs. Master the rules first, then apply your target engine's syntax.

## 2. Why Avoid Running One Huge UPDATE/DELETE by Default?

Suppose a table has 20 million expired log records:

~~~sql
-- Illustrative requirement only; DO NOT run directly on live data:
DELETE FROM nhat_ky
WHERE xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07';
~~~

In many systems, a single monolithic statement causes:

| Issue | Manifestation |
| --- | --- |
| Long transactions | Locks and transaction resources held for long durations |
| Heavy log/WAL spikes | Disk, replication, or redo/undo logs under heavy load |
| Contention with online traffic | Concurrent INSERT/UPDATE calls wait or deadlock |
| Hard to pause | Once running, no clean checkpoints between slices |
| Costly rollbacks | Discovering a mistake late makes unwinding expensive |
| Operational limits | Stretches maintenance windows and spikes replica lag |

Batching creates **small COMMIT checkpoints** and throttles pace, yet brings trade-offs:

- Multiple statements and commits incur overhead.
- Each batch can observe **different committed snapshots** under isolation levels like `READ COMMITTED`.
- Rows locked by other sessions may block or be temporarily skipped.
- Improperly saved progress or unstable sort orders can skip or double-process rows.

Hence "batching" is an **operational and correctness strategy**, not an automatic performance guarantee for every table.

## 3. PostgreSQL Practice Dataset

We use two temporary tables: a requests table for **batched status updates**, and a log table for **batched deletes**. `TEMP` tables exist only within the current PostgreSQL session.

### 3.1. Request Queue

~~~sql
CREATE TEMP TABLE yeu_cau_lo (
    id BIGINT PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    trang_thai TEXT NOT NULL
        CHECK (trang_thai IN (
            'CHO_XU_LY', 'DANG_XU_LY', 'HOAN_TAT', 'DA_HUY'
        )),
    muc_uu_tien INTEGER NOT NULL
        CHECK (muc_uu_tien BETWEEN 1 AND 5),
    tao_luc TIMESTAMPTZ NOT NULL,
    nhan_luc TIMESTAMPTZ,
    so_lan_nhan INTEGER NOT NULL DEFAULT 0
        CHECK (so_lan_nhan >= 0)
);

INSERT INTO yeu_cau_lo
    (id, to_chuc_id, trang_thai, muc_uu_tien, tao_luc)
VALUES
    (101, 10, 'CHO_XU_LY', 3, '2026-10-01 08:00:00+07'),
    (102, 10, 'CHO_XU_LY', 2, '2026-10-01 08:00:00+07'),
    (103, 10, 'CHO_XU_LY', 3, '2026-10-01 09:00:00+07'),
    (104, 10, 'HOAN_TAT',   5, '2026-10-01 07:00:00+07'),
    (105, 10, 'CHO_XU_LY', 1, '2026-10-02 08:00:00+07'),
    (106, 20, 'CHO_XU_LY', 4, '2026-10-01 08:00:00+07'),
    (107, 20, 'CHO_XU_LY', 3, '2026-10-02 08:00:00+07'),
    (108, 10, 'CHO_XU_LY', 3, '2026-10-01 10:00:00+07'),
    (109, 10, 'CHO_XU_LY', 2, '2026-10-02 09:00:00+07'),
    (110, 10, 'DA_HUY',    5, '2026-10-01 06:00:00+07');
~~~

There are **10 rows**. Within organization `10`, **6 requests have status `CHO_XU_LY`**: 101, 102, 103, 105, 108, and 109. IDs 104 and 110 are no longer queued; 106 and 107 belong to organization 20. In the examples, this exact ID list serves as the reference for batched updates.

Columns:

- `id`: unique primary key and **tie-breaker** for identical timestamps.
- `to_chuc_id`: restricts operations to the target organization.
- `trang_thai`: predicate telling whether the request **still needs claiming**.
- `muc_uu_tien`: higher number means higher priority.
- `tao_luc`: creation timestamp; prioritizes older queued rows first.
- `nhan_luc` and `so_lan_nhan`: claim-tracking fields.

### 3.2. Logs to Retain or Delete

~~~sql
CREATE TEMP TABLE nhat_ky_lo (
    id BIGINT PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    xay_ra_luc TIMESTAMPTZ NOT NULL,
    loai_su_kien TEXT NOT NULL,
    giu_lai BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO nhat_ky_lo
    (id, to_chuc_id, xay_ra_luc, loai_su_kien, giu_lai)
VALUES
    (201, 10, '2026-09-01 08:00:00+07', 'LOGIN', FALSE),
    (202, 10, '2026-09-02 08:00:00+07', 'LOGIN', FALSE),
    (203, 10, '2026-09-02 08:00:00+07', 'AUDIT', TRUE),
    (204, 10, '2026-09-03 08:00:00+07', 'LOGIN', FALSE),
    (205, 10, '2026-09-04 08:00:00+07', 'LOGIN', FALSE),
    (206, 10, '2026-09-05 08:00:00+07', 'LOGIN', FALSE),
    (207, 10, '2026-10-03 08:00:00+07', 'LOGIN', FALSE),
    (208, 20, '2026-09-01 08:00:00+07', 'LOGIN', FALSE),
    (209, 20, '2026-09-02 08:00:00+07', 'LOGIN', FALSE),
    (210, 10, '2026-09-06 08:00:00+07', 'LOGIN', FALSE);
~~~

Suppose retention policy states:

> Delete only organization 10 logs with `xay_ra_luc < 2026-10-01 00:00:00+07` **and** `giu_lai = FALSE`.

Qualifying IDs are **201, 202, 204, 205, 206, 210** (**6 rows**). ID 203 is held for audit, ID 207 is not yet expired, and 208–209 belong to another organization.

**This is purely synthetic data.** Before deleting real data, verify retention policies, permissions, legal holds, and backup/recovery plans. Never use illustrative queries to purge production tables indiscriminately.

### 3.3. Inspecting Data and Counts Before Processing

~~~sql
SELECT id, to_chuc_id, trang_thai, muc_uu_tien, tao_luc
FROM yeu_cau_lo
ORDER BY to_chuc_id, muc_uu_tien DESC, tao_luc, id;

SELECT id, to_chuc_id, xay_ra_luc, giu_lai
FROM nhat_ky_lo
ORDER BY to_chuc_id, xay_ra_luc, id;

SELECT COUNT(*) AS so_nhat_ky_du_dieu_kien
FROM nhat_ky_lo
WHERE to_chuc_id = 10
  AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND giu_lai = FALSE;
~~~

The final `COUNT(*)` on initial data is **6**.

## 4. Batch Selection Order Must Be Defined

A `WHERE` clause only specifies **the set of eligible rows**. When processing "oldest first" or "highest priority first," you must also define **candidate selection order**.

### 4.1. Business-Meaningful Ordering

Example selecting the two highest-priority requests for organization 10:

~~~sql
SELECT id, muc_uu_tien, tao_luc
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY'
ORDER BY muc_uu_tien DESC, tao_luc ASC, id ASC
LIMIT 2;
~~~

On sample data, the two candidates are **101 and 103**:

- Both have priority 3;
- 101 was created at 08:00 and 103 at 09:00;
- Priorities 2 and 1 come after priority 3.

Without `id`, two rows with identical priority and `tao_luc` tie. A **unique tie-breaker** makes the ordering deterministic and usable as a continuation cursor.

### 4.2. Selection Order Is Not Physical Update Order

Crucial distinction:

- `ORDER BY ... LIMIT` in the **batch-selection query** determines *which IDs* get chosen.
- When `UPDATE`/`DELETE` executes, the DBMS **does not necessarily touch rows in SELECT order**.
- Rows returned by `RETURNING`/`OUTPUT` **are not guaranteed** to arrive in selection order.

To display IDs in order, **sort the final result set**; if strict one-by-one execution order is required, design explicit transaction coordination rather than relying on a subquery's `ORDER BY`.

### 4.3. Stable Ordering Depends on Source Data

For key-based continuation:

~~~sql
ORDER BY tao_luc ASC, id ASC
~~~

`id` must uniquely identify rows, and `tao_luc` should be **immutable during the scan**. If another actor updates `tao_luc` between batches, a row can jump across the cursor boundary and get skipped or revisited.

In priority queues, `muc_uu_tien` may change dynamically. Thus a long-lived cursor on `(muc_uu_tien, tao_luc, id)` needs explicit handling for priority changes; never assume it behaves identically to always picking the highest remaining priority.

## 5. PostgreSQL Has No Simple UPDATE ... LIMIT

PostgreSQL does not directly support:

~~~sql
-- Not valid PostgreSQL syntax:
-- UPDATE yeu_cau_lo
-- SET trang_thai = 'DANG_XU_LY'
-- WHERE trang_thai = 'CHO_XU_LY'
-- ORDER BY id
-- LIMIT 2;
~~~

Instead, you typically **select IDs in a CTE/subquery**, then `UPDATE` those exact IDs.

### 5.1. Batched UPDATE Pattern via CTE

~~~sql
BEGIN;

WITH ung_vien AS (
    SELECT id
    FROM yeu_cau_lo
    WHERE to_chuc_id = 10
      AND trang_thai = 'CHO_XU_LY'
    ORDER BY muc_uu_tien DESC, tao_luc, id
    LIMIT 2
    FOR UPDATE SKIP LOCKED
)
UPDATE yeu_cau_lo AS y
SET trang_thai = 'DANG_XU_LY',
    nhan_luc = CURRENT_TIMESTAMP,
    so_lan_nhan = y.so_lan_nhan + 1
FROM ung_vien AS u
WHERE y.id = u.id
RETURNING
    y.id,
    y.to_chuc_id,
    y.trang_thai,
    y.so_lan_nhan;

ROLLBACK;
~~~

When **no other worker holds locks**, this claims at most **2 requests**, IDs **101 and 103**. `ROLLBACK` undoes changes so you can re-run the example without recreating tables.

To actually process a batch, the application calls `COMMIT` instead of `ROLLBACK` after verifying and completing required transactional work.

Breakdown:

1. CTE `ung_vien` picks **at most 2 rows** still in `CHO_XU_LY` for organization 10.
2. `ORDER BY` sets selection priority.
3. `FOR UPDATE` locks candidate rows.
4. `SKIP LOCKED` skips rows currently locked by another transaction instead of waiting (per PostgreSQL rules).
5. `UPDATE ... FROM ung_vien` modifies only selected IDs.
6. `RETURNING` reports **rows actually updated**, not the whole table.

This is a classic **queue-claim** pattern, though it has operational and fairness caveats covered in the concurrency section.

### 5.2. Why Repeat the Status Predicate?

`WHERE trang_thai = 'CHO_XU_LY'` inside the CTE defines the **remaining claimable set**. Once UPDATE transitions rows to `DANG_XU_LY`, those rows **no longer qualify for the next batch**.

Thus a loop **without OFFSET** advances safely by state:

~~~text
Pass 1: pick 2 CHO_XU_LY rows → set DANG_XU_LY → COMMIT
Pass 2: pick 2 remaining CHO_XU_LY rows → set DANG_XU_LY → COMMIT
Pass 3: pick 2 remaining rows → set DANG_XU_LY → COMMIT
Pass 4: no CHO_XU_LY rows remain → evaluate stopping condition
~~~

On the initial data, organization 10 has **6** waiting requests, so with no concurrent edits or errors, batch size 2 takes **3 update passes**, and the fourth pass sees 0 rows.

**Note:** after claiming `DANG_XU_LY`, a worker still has to **execute business work** and transition to `HOAN_TAT` or an error state. The example above covers **batched claiming**, not a full queue engine.

### 5.3. When SKIP LOCKED Is Unnecessary

A maintenance job with **a single worker** can use standard `FOR UPDATE` or transaction-protected DML conditions. `SKIP LOCKED` helps when **multiple workers must avoid blocking each other**, yet it can temporarily skip locked rows and complicates confirming "all work is done."

Never add `SKIP LOCKED` to every batched UPDATE/DELETE out of habit.

## 6. PostgreSQL: Batched DELETE with a CTE

For old logs, we want to delete **at most 3 rows** per pass, prioritizing the oldest timestamps:

~~~sql
BEGIN;

WITH can_xoa AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND giu_lai = FALSE
    ORDER BY xay_ra_luc, id
    LIMIT 3
    FOR UPDATE SKIP LOCKED
)
DELETE FROM nhat_ky_lo AS n
USING can_xoa AS x
WHERE n.id = x.id
RETURNING
    n.id,
    n.to_chuc_id,
    n.xay_ra_luc;

ROLLBACK;
~~~

With no lock contention, the three IDs are **201, 202, 204**. ID **203 is not deleted** because `giu_lai = TRUE`. `RETURNING` returns three rows, yet **never rely on output order** to build a cursor.

Replacing `ROLLBACK` with `COMMIT` and repeating:

| Pass | Deletion Candidates by `ORDER BY` | Remaining Eligible After COMMIT |
| ---: | --- | ---: |
| 1 | 201, 202, 204 | 3 |
| 2 | 205, 206, 210 | 0 |
| 3 | None | 0 |

**Keep `WHERE` conditions identical across every pass.** Accidentally dropping `to_chuc_id = 10` or `giu_lai = FALSE` lets the loop delete another organization's data or protected audit rows.

### 6.1. DELETE Without OFFSET

Conveniently, **deleted rows vanish from the candidate set**, so the next pass simply selects from **remaining eligible rows**, always starting from the top.

Example:

~~~sql
WITH can_xoa AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND NOT giu_lai
    ORDER BY xay_ra_luc, id
    LIMIT 3
)
DELETE FROM nhat_ky_lo AS n
USING can_xoa AS x
WHERE n.id = x.id
RETURNING n.id;
~~~

After `COMMIT`, re-running the exact same statement picks the remaining eligible IDs. No `offset = offset + 3` variable needed.

### 6.2. Choosing Between CTE+IN and CTE+USING

In PostgreSQL, two common patterns:

~~~sql
WITH can_xoa AS (
    SELECT id FROM nhat_ky_lo
    WHERE to_chuc_id = 10
    ORDER BY id
    LIMIT 3
)
DELETE FROM nhat_ky_lo
WHERE id IN (SELECT id FROM can_xoa);
~~~

and:

~~~sql
WITH can_xoa AS (
    SELECT id FROM nhat_ky_lo
    WHERE to_chuc_id = 10
    ORDER BY id
    LIMIT 3
)
DELETE FROM nhat_ky_lo AS n
USING can_xoa AS x
WHERE n.id = x.id;
~~~

Both **can** affect the same ID set under appropriate conditions. For multi-worker concurrency, evaluate locking candidates with `FOR UPDATE SKIP LOCKED` in the CTE along with proper deletion predicates and transactions. These snippets intentionally omit retention predicates to show syntax shape—**not queries to run for real log purging**.

## 7. Golden Rule: Never Use OFFSET to Walk a Mutating Set

A classic bug:

~~~text
Batch 1: take OFFSET 0 LIMIT 2 then DELETE
Batch 2: take OFFSET 2 LIMIT 2 then DELETE
Batch 3: take OFFSET 4 LIMIT 2 then DELETE
~~~

Suppose initially there are six IDs:

~~~text
Initial:   [1, 2, 3, 4, 5, 6]
Batch 1 deletes: [1, 2]
Remaining: [3, 4, 5, 6]
Batch 2 OFFSET 2 LIMIT 2 on REMAINING → [5, 6]
Result:    [3, 4] were skipped!
~~~

In `UPDATE`, the exact same bug happens whenever updating causes rows to **stop matching the `WHERE` clause**. After each pass, the candidate set shrinks; `OFFSET` skips more and more unprocessed rows.

**Two generally sound strategies:**

1. **Re-query remaining eligible rows:** each pass runs `WHERE status='CHO_XU_LY' ORDER BY ... LIMIT N`, transitioning status so rows leave the set (or `DELETE` removing them).
2. **Keyset/cursor:** track the last processed sort key and pick rows **strictly greater than that key** on the next pass, given stable ordering.

These strategies fit different cases. Not every task needs a cursor, and cursors are safe only when advancing past keys **never skips unprocessed rows that could still appear behind the cursor**.

## 8. Continuation Style 1: Always Pull from Remaining Eligible Rows

This is the natural approach when each pass **removes processed rows from the candidate set**.

Examples:

- `UPDATE` from `CHO_XU_LY` to `DANG_XU_LY`;
- `UPDATE da_xu_ly = TRUE` with `WHERE da_xu_ly = FALSE`;
- `DELETE` expired rows;
- `UPDATE` a migration flag from `chua_chuyen = TRUE` to `FALSE`.

### 8.1. Pseudocode for a Cleanup Job

~~~text
batchSize = 3
cutoff = finalized retention cutoff timestamp

loop:
    BEGIN transaction
    deletedRows = execute DELETE-batch query with cutoff and batchSize
    COMMIT transaction

    log deletedRows count
    if deletedRows == 0:
        verify no locked/pending candidates remain per policy
        if truly finished: break
~~~

This is **application-level orchestration pseudocode**, not runnable SQL. Production jobs must handle errors, rollbacks, retry caps, timeouts, and graceful shutdowns.

### 8.2. Never Leave the Eligibility Condition Always True

Dangerous example:

~~~sql
-- Does NOT advance toward completion:
-- UPDATE yeu_cau_lo
-- SET so_lan_nhan = so_lan_nhan + 1
-- WHERE trang_thai = 'CHO_XU_LY'
-- LIMIT ...;
~~~

Incrementing `so_lan_nhan` without **changing status or progress flag** leaves modified rows **still matching `trang_thai = 'CHO_XU_LY'`**, causing an infinite loop.

Every loop needs a **progress invariant**: processed rows either exit the filter set, or a cursor advances monotonically across a stable key.

### 8.3. Stopping Conditions Based on Actually Affected Rows

If after each DELETE pass:

~~~text
deletedRows = 3 → likely more work remains, continue
deletedRows = 1 → may be the final batch, still confirm
deletedRows = 0 → may be finished, or all remaining candidates are locked/unavailable
~~~

**Never treat `deletedRows < batchSize` as absolute proof no rows remain** in multi-worker or `SKIP LOCKED` systems. Locked rows may have been skipped despite qualifying, and concurrent inserts/updates may add eligible rows mid-job.

## 9. Continuation Style 2: Keyset Cursor

Keyset pagination uses **the sort key of the last processed row**, rather than skipping row counts with `OFFSET`.

Suppose processing by ascending `id`:

~~~sql
SELECT id
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

`:last_id` and `:batch_size` are **application-bound parameters**. If the prior batch ended at ID 103, the next starts at `id > 103`, not `OFFSET 3`.

### 9.1. Simple Keyset Loop

~~~text
lastId = 0
loop:
    fetch up to N rows WHERE id > lastId ORDER BY id
    process/write exact selected IDs
    if no rows:
        stop or wait/retry per policy
    if succeeded:
        lastId = max ID in completed batch
        save checkpoint consistently with the write operation
~~~

Advantage: `id > lastId` leverages the primary key index and avoids **skipping ever-larger OFFSETs**.

Safety prerequisites:

- `id` is immutable;
- Ordering is **unique and deterministic**;
- No unprocessed rows with `id <= lastId` appear behind the cursor due to late arrivals, predicate shifts, or skips;
- Checkpoints and data writes stay consistent;
- Clear boundaries or completion rules exist for data arriving mid-job.

### 9.2. Composite Keyset: Timestamp and ID

When processing chronologically with possible timestamp ties:

~~~sql
SELECT id, tao_luc
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND (tao_luc, id) > (
      :last_tao_luc,
      :last_id
  )
ORDER BY tao_luc, id
LIMIT :batch_size;
~~~

PostgreSQL supports **row constructor comparison** evaluated left to right. With `(tao_luc, id)`:

~~~text
If tao_luc > last_tao_luc            → row comes after
If tao_luc = last_tao_luc
   and id > last_id                  → row comes after
If tao_luc < last_tao_luc            → row comes before
~~~

Because `id` is unique and both columns are `NOT NULL` in the sample table, the pair forms a **total ordering** suitable for continuation.

**Note:** do not assume `(tao_luc, id) > (...)` is portable verbatim across all DBMSs. SQL Server, for instance, typically needs the explicit form:

~~~sql
WHERE tao_luc > @last_tao_luc
   OR (tao_luc = @last_tao_luc AND id > @last_id)
~~~

### 9.3. The Cursor Must Match ORDER BY Direction

If sorting by `ORDER BY muc_uu_tien DESC, tao_luc ASC, id ASC`, the continuation predicate **cannot** simply be `id > last_id`. You need a lexicographic comparison matching **each column's ASC/DESC direction**, and `muc_uu_tien` must not mutate and move rows across batches.

When priority changes dynamically, **re-picking the highest remaining eligible rows each pass** is usually safer than a one-way cursor across mutable priority.

## 10. PostgreSQL: Keyset UPDATE with Checkpointing

Suppose we mark `CHO_XU_LY` requests for organization 10 in **ascending ID order** using `:last_id` stored by the application:

~~~sql
WITH ung_vien AS (
    SELECT id
    FROM yeu_cau_lo
    WHERE to_chuc_id = 10
      AND trang_thai = 'CHO_XU_LY'
      AND id > :last_id
    ORDER BY id
    LIMIT :batch_size
    FOR UPDATE
),
da_cap_nhat AS (
    UPDATE yeu_cau_lo AS y
    SET trang_thai = 'DANG_XU_LY',
        nhan_luc = CURRENT_TIMESTAMP,
        so_lan_nhan = y.so_lan_nhan + 1
    FROM ung_vien AS u
    WHERE y.id = u.id
    RETURNING y.id
)
SELECT id
FROM da_cap_nhat
ORDER BY id;
~~~

The outer `SELECT` **sorts returned IDs**. The app can save the last ID as its checkpoint **after the statement and transaction commit successfully**.

**Safety detail:** this example uses `FOR UPDATE` (without `SKIP LOCKED`) so it never silently glides past a lower ID that happens to be locked. Mixing a one-way cursor with `SKIP LOCKED` easily causes:

~~~text
ID 101 is locked by another worker → SKIP LOCKED skips it
Current batch claims 102 and 103 → saves lastId = 103
ID 101 unlocks and remains CHO_XU_LY
Next pass WHERE id > 103 → will never revisit 101
~~~

That is the **cursor + SKIP LOCKED skip bug**. With `SKIP LOCKED`, either **re-scan remaining eligible rows** or add an explicit **revisit/mark** mechanism for skipped keys.

### 10.1. Never Advance Checkpoints Before Writes Commit

If the app persists `lastId = 103` to an external store **before UPDATE commits** and the transaction rolls back, the next run skips IDs 101–103 even though they were never processed.

Stronger patterns:

- Save the checkpoint and update data inside **the same transaction** when the checkpoint lives in the same database; or
- Make operations **idempotent** with retries and reconciliation when checkpoints live externally; or
- Avoid cursors altogether and drive progress from **remaining eligible status**.

### 10.2. Keyset Does Not Mean Fixed Snapshot

Under `READ COMMITTED`, each statement sees newly committed data. A row with an ID below the checkpoint that **commits late** will not be scanned. If you must process an exact snapshot at job start, establish a **high-water mark**, stage a work manifest, or use appropriate snapshot/partition strategies.

## 11. Locking Scope with Cutoffs and High-Water Marks

A batch job can run for minutes or hours while the system keeps creating records. Using `WHERE tao_luc < CURRENT_TIMESTAMP` on every pass lets the **boundary slide forward**, feeding endless new work into the job.

For cleanup jobs, **fix a cutoff** at the start:

~~~text
cutoff = 2026-10-01 00:00:00+07
Every batch uses this exact cutoff
Never recompute cutoff = NOW() on every pass
~~~

Example:

~~~sql
SELECT id, xay_ra_luc
FROM nhat_ky_lo
WHERE to_chuc_id = 10
  AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND giu_lai = FALSE
ORDER BY xay_ra_luc, id
LIMIT 3;
~~~

A fixed predicate makes it clear **which data period** a job run covers.

### 11.1. Key-Based High-Water Mark

If a table has a monotonically increasing key and business rules say "process only records existing at start time," the job can capture the **maximum key** `high_id`:

~~~sql
-- Pattern only for establishing a target-set upper bound.
SELECT MAX(id) AS high_id
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY';
~~~

Subsequent batches add `AND id <= :high_id`. Keep in mind:

- Auto-generated IDs **do not necessarily match commit order**. A transaction with a lower ID can commit after one with a higher ID.
- Keys below `high_id` may still appear late in some systems.
- Status flags can change mid-job.

Therefore, an **ID high-water mark is only a key bound**, not automatically an exact transactional snapshot of all existing rows. When you need an **exact point-in-time set**, use snapshots, queue manifests, staging tables, or consistent locking.

### 11.2. Time Cutoffs and Cursor Keys Play Different Roles

- **Cutoff:** limits the business domain eligible for processing, e.g., "older than 30 days."
- **Cursor:** marks how far the scan has progressed in selection order, e.g., `(xay_ra_luc, id)`.

A query may need **both**:

~~~sql
SELECT id, xay_ra_luc
FROM nhat_ky_lo
WHERE to_chuc_id = 10
  AND giu_lai = FALSE
  AND xay_ra_luc < :cutoff
  AND (xay_ra_luc, id) > (:last_time, :last_id)
ORDER BY xay_ra_luc, id
LIMIT :batch_size;
~~~

For a reliable cursor, `xay_ra_luc` must be immutable and skipped rows must be revisited. For pure `DELETE` cleanup, **pulling from remaining eligible rows without a cursor** is usually simpler.

## 12. Extracting Exact Continuation Points from DML Results

In PostgreSQL, `UPDATE ... RETURNING` and `DELETE ... RETURNING` return affected rows, yet **never assume `RETURNING` order**.

Example:

~~~sql
WITH can_xoa AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND NOT giu_lai
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
    ORDER BY xay_ra_luc, id
    LIMIT 3
),
da_xoa AS (
    DELETE FROM nhat_ky_lo AS n
    USING can_xoa AS x
    WHERE n.id = x.id
    RETURNING n.id, n.xay_ra_luc
)
SELECT id, xay_ra_luc
FROM da_xoa
ORDER BY xay_ra_luc, id;
~~~

The outer `SELECT` enforces **sorted presentation** of deleted rows. If using keyset pagination, the app takes the **last key pair in sorted order** as its cursor once DML and transaction succeed.

Still, avoid combining cursors with `SKIP LOCKED` without a revisit plan as noted in section 10. `RETURNING` can also come back empty due to **no eligible rows**, **lock contention/skipping**, or **changing predicates**, so interpret empty batches according to your operational model.

### 12.1. DML RETURNING Does Not Prove COMMIT

~~~sql
BEGIN;

DELETE FROM nhat_ky_lo
WHERE id = 201
RETURNING id;

ROLLBACK;
~~~

`DELETE` returns ID **201**, yet `ROLLBACK` restores the row. If an external system already received "ID 201 permanently deleted" before transaction completion, the two systems fall out of sync.

Durable checkpoints, audit logs, and external events must depend on **commit state**, not merely a DML result set.

## 13. Multiple Workers: Row Locking and SKIP LOCKED

In a queue system, multiple processes may search for `CHO_XU_LY` rows simultaneously. If two workers both run:

~~~sql
SELECT id
FROM yeu_cau_lo
WHERE trang_thai = 'CHO_XU_LY'
ORDER BY id
LIMIT 2;
~~~

and **afterward** run separate UPDATEs without proper transactions, locks, or optimistic predicates, both see the same IDs and race to claim the same work.

### 13.1. Atomic Claim via Locked CTE

PostgreSQL pattern:

~~~sql
WITH can_nhan AS (
    SELECT id
    FROM yeu_cau_lo
    WHERE to_chuc_id = 10
      AND trang_thai = 'CHO_XU_LY'
    ORDER BY muc_uu_tien DESC, tao_luc, id
    LIMIT 2
    FOR UPDATE SKIP LOCKED
)
UPDATE yeu_cau_lo AS y
SET trang_thai = 'DANG_XU_LY',
    nhan_luc = CURRENT_TIMESTAMP,
    so_lan_nhan = y.so_lan_nhan + 1
FROM can_nhan AS c
WHERE y.id = c.id
RETURNING y.id, y.nhan_luc, y.so_lan_nhan;
~~~

Selecting and updating inside **one DML statement** eliminates the gap between "reading candidates" and "claiming state."

`SKIP LOCKED` means **do not wait on rows currently locked by another transaction** within PostgreSQL's locking rules. It **does not guarantee strict FIFO order**, does not block schema changes, and does not provide a global consistent queue snapshot. PostgreSQL still takes appropriate table-level locks per statement rules.

### 13.2. Locked Rows Can Be Temporarily Skipped

Suppose row 101 is locked by another transaction; worker B using `SKIP LOCKED` claims 103 and 108 first. Once 101 unlocks, it still must be picked up on a later pass if it remains `CHO_XU_LY`.

This suits **throughput-oriented** queues, not workloads requiring **strict chronological completion** regardless of slow workers. `ORDER BY` specifies **claim priority among lockable rows**, not a contract on task completion order.

### 13.3. Starvation and Retries

A row repeatedly locked or bypassed can suffer **starvation**. Plan for:

- Sweeper jobs checking rows queued too long;
- Retry mechanisms once locks release;
- Retry caps and dead-letter/failure policies;
- Monitoring age of the oldest unprocessed row;
- Handling workers that crash after setting `DANG_XU_LY`.

Never see `0 rows RETURNING` in a single `SKIP LOCKED` pass and declare **queue empty**.

### 13.4. Claiming and Executing Work Are Two Separate Phases

If the task sends emails, calls APIs, or runs multi-minute computations, never hold database transactions or row locks **across external work**. Common design:

~~~text
Short transaction:
  Claim rows → set DANG_XU_LY → record lease/owner/nhan_luc → COMMIT

Perform work outside transaction:
  Call external systems or process payload

Next short transaction:
  Confirm outcome → transition to HOAN_TAT/THAT_BAI
~~~

If a worker crashes after claiming, rows can get **stuck in DANG_XU_LY**. Production queues use **lease expiration** (`lease_until`), worker ownership, retry counters, and idempotent handlers. The sample table only includes `nhan_luc` and `so_lan_nhan` as an introduction; it is **not yet a complete fault-tolerant queue**.

## 14. Stopping Conditions Under Concurrency

Suppose worker 1 runs cleanup while another session holds locks on old rows. Worker 1's `SKIP LOCKED` pass may return **0 rows** even when eligible records still exist.

At least three states exist:

1. **Truly finished:** no rows match the cutoff and retention policy.
2. **Work exists, currently locked:** the current batch skipped them.
3. **Work arrived after check:** another transaction committed new matching rows.

A practical loop needs explicit stopping logic:

~~~text
If batch returned > 0 rows:
    COMMIT, record progress, continue

If batch returned 0 rows:
    do not assume completion in a SKIP LOCKED model
    re-check eligible set / active workers / cutoff per policy
    if locked rows remain: wait or schedule next pass
    if no work remains in finalized scope: finish

On error:
    ROLLBACK, log details, retry with bounds or escalate
~~~

**Avoid tight busy-wait loops** that hammer the database. Use sleep/backoff, cron schedules, or queue notifications in the application; scheduling logic sits outside a single SQL `UPDATE`.

### 14.1. Re-Counting Can Still Race

A query:

~~~sql
SELECT COUNT(*)
FROM nhat_ky_lo
WHERE to_chuc_id = 10
  AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND giu_lai = FALSE;
~~~

reports matching rows **at that read's snapshot**, without stopping another transaction from changing data immediately afterward. When you need a **global, strict** guarantee that a specific point-in-time set was completely cleared, design stricter synchronization, snapshots, or scope-marking mechanisms.

## 15. Short Transactions and Error Handling

Each batch should be a **self-contained, verifiable transaction**:

~~~sql
BEGIN;

WITH can_xoa AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND NOT giu_lai
    ORDER BY xay_ra_luc, id
    LIMIT 3
    FOR UPDATE
)
DELETE FROM nhat_ky_lo AS n
USING can_xoa AS c
WHERE n.id = c.id
RETURNING n.id;

-- In production: COMMIT if all checks pass.
ROLLBACK;
~~~

The example uses `ROLLBACK` to preserve practice data. In real jobs, calling `COMMIT` after each batch avoids holding one huge transaction open across millions of rows.

### 15.1. Per-Batch COMMIT Exposes Intermediate States

Because each committed batch becomes visible to other sessions, a multi-batch job is **not atomic across the whole table**. After two batches, some old records are deleted while others remain.

If business rules demand **"all updates succeed together, or none at all,"** multiple small commits **violate** that atomicity requirement. Use shadow tables, partition swaps, staged pointer flips, or a single transaction (accepting its cost).

### 15.2. Deadlocks and Retries

Workers locking rows in different orders can trigger deadlocks. The DBMS aborts one transaction. The application must:

- Detect retriable errors;
- `ROLLBACK` the failed transaction;
- Retry the **entire batch** per policy rather than assuming partial progress;
- Apply backoff and retry limits;
- Avoid emitting irreversible external side effects before commit.

Selecting candidates in a **consistent order** reduces contention, though it cannot eliminate all deadlocks.

### 15.3. Transaction Isolation Levels

In PostgreSQL `READ COMMITTED`, separate transactions see newly committed data. Batched jobs normally **intentionally** accept that each batch reads fresh committed state.

`REPEATABLE READ` and `SERIALIZABLE` enforce stricter snapshot and conflict rules; raising isolation does not magically unify independent transactions into one global job snapshot. Pick an isolation level matching your exact needs and continuation design.

## 16. Batched UPDATE/DELETE When Conditions Shift Mid-Run

Suppose a job filters:

~~~sql
WHERE trang_thai = 'CHO_XU_LY'
~~~

While the job runs, another process cancels a request from `CHO_XU_LY` to `DA_HUY`. If the app **selects IDs in one statement** and **updates them in a separate statement** without locking or re-checking status, it can overwrite the cancellation.

### 16.1. Re-Checking Conditions in DML When Selection Is Separate

Defensive pattern:

~~~sql
-- When IDs came from an earlier selection step,
-- the application must still verify state at write time.
UPDATE yeu_cau_lo
SET trang_thai = 'DANG_XU_LY',
    nhan_luc = CURRENT_TIMESTAMP,
    so_lan_nhan = so_lan_nhan + 1
WHERE id = :id_ung_vien
  AND to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY'
RETURNING id, trang_thai;
~~~

If the ID was already canceled, UPDATE returns **0 rows** instead of overwriting to `DANG_XU_LY`.

**Note:** adding `WHERE` alone does not prevent every multi-row, multi-step race. For atomic claiming, use locked candidate DML or optimistic concurrency with a **version column**.

### 16.2. Optimistic Locking with Version

Another design uses a version column:

~~~sql
-- Pattern for a hypothetical table having column phien_ban:
UPDATE yeu_cau
SET trang_thai = 'DANG_XU_LY',
    phien_ban = phien_ban + 1
WHERE id = :id
  AND phien_ban = :phien_ban_da_doc
  AND trang_thai = 'CHO_XU_LY';
~~~

If 0 rows are affected, the row changed since read; reload/resolve conflicts instead of blindly reporting success. This avoids holding early locks, provided versioning and retries are implemented cleanly.

### 16.3. When the Sort Key Gets Modified

With keyset cursor `(tao_luc, id)`, if `tao_luc` is updated:

~~~text
Row 150 was ahead of the cursor
Mid-job, tao_luc is updated to before the cursor
Next pass WHERE (tao_luc,id) > last_key misses row 150
~~~

Avoid this by using **immutable** sort keys, staging/snapshotting target sets, or re-scanning remaining eligible rows. For queues with dynamic priorities, **pulling from the top of unclaimed eligible rows** is far more reliable.

## 17. MySQL: Single-Table UPDATE/DELETE with ORDER BY and LIMIT

MySQL offers convenient syntax for **single-table** operations:

~~~sql
-- MySQL: single-table UPDATE
UPDATE yeu_cau
SET trang_thai = 'DANG_XU_LY'
WHERE to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY'
ORDER BY muc_uu_tien DESC, tao_luc, id
LIMIT 2;
~~~

and:

~~~sql
-- MySQL: single-table DELETE
DELETE FROM nhat_ky
WHERE to_chuc_id = 10
  AND xay_ra_luc < '2026-10-01 00:00:00'
  AND giu_lai = 0
ORDER BY xay_ra_luc, id
LIMIT 3;
~~~

In MySQL **single-table UPDATE/DELETE**, `ORDER BY` and `LIMIT` bound and prioritize the modified rows. Keep four caveats in mind:

1. **Multi-table UPDATE/DELETE** has different syntax/limits and does not support all `ORDER BY`/`LIMIT` combinations like single-table DML.
2. Application order matters specifically for unique key updates; never assume triggers, external side effects, or commits finish in that exact order.
3. One batch runs in one transaction; multi-batch loops need orchestration in application code or stored procedures.
4. With `LIMIT`, matched vs. actually changed rows reported by MySQL/drivers can vary by configuration.

### 17.1. A Trap When Relying on UPDATE Affected Rows

Suppose:

~~~sql
UPDATE yeu_cau
SET trang_thai = 'CHO_XU_LY'
WHERE trang_thai = 'CHO_XU_LY'
ORDER BY id
LIMIT 10;
~~~

This assigns the **same value**. No progress is made; depending on client/driver settings, affected rows may report **matched rows** (10) or **changed rows** (0). Either way, the loop **cannot make progress**.

Ensure each pass **changes state so rows leave WHERE**, or advance a cursor on a stable key.

### 17.2. MySQL Lacks PostgreSQL-Style RETURNING

Mainstream MySQL 8.x lacks `UPDATE ... RETURNING id` or `DELETE ... RETURNING id` in PostgreSQL's style. To know the exact IDs affected for checkpoints/audits, select and lock candidates first with `SELECT ... FOR UPDATE` inside the same transaction, then run DML by ID and record the ID set while guarding against races.

MySQL 8 supports `SKIP LOCKED` in appropriate locking contexts; verify isolation level, storage engine, and exact syntax. **Never copy PostgreSQL DML CTEs with `RETURNING` directly to MySQL.**

## 18. SQL Server: TOP Alone Does Not Impose Order

SQL Server supports `TOP (N)` in `UPDATE` and `DELETE`, yet:

~~~sql
-- SQL Server:
UPDATE TOP (100) dbo.YeuCau
SET TrangThai = N'DANG_XU_LY'
WHERE TrangThai = N'CHO_XU_LY';
~~~

**does not guarantee** which qualifying rows get selected in your desired order. `TOP` alone in DML cannot express "the 100 oldest rows."

### 18.1. Selecting Ordered TOP Inside a CTE

T-SQL pattern:

~~~sql
;WITH UngVien AS (
    SELECT TOP (100) Id
    FROM dbo.YeuCau
    WHERE ToChucId = 10
      AND TrangThai = N'CHO_XU_LY'
    ORDER BY TaoLuc ASC, Id ASC
)
UPDATE y
SET TrangThai = N'DANG_XU_LY'
OUTPUT INSERTED.Id, INSERTED.TrangThai
FROM dbo.YeuCau AS y
JOIN UngVien AS u
    ON u.Id = y.Id;
~~~

`ORDER BY` with `TOP (100)` inside the CTE defines **the candidate ID set**. `OUTPUT` returns actually updated IDs, yet **OUTPUT row order is not guaranteed**.

This illustrates **ordered selection**, not a complete concurrent queue. With concurrent sessions, manage locking, isolation, changed rows, and retries (e.g., evaluating `UPDLOCK`/`READPAST` per SQL Server rules).

### 18.2. Batched DELETE with Ordered Candidates

~~~sql
;WITH CanXoa AS (
    SELECT TOP (100) Id
    FROM dbo.NhatKy
    WHERE ToChucId = 10
      AND XayRaLuc < @Cutoff
      AND GiuLai = 0
    ORDER BY XayRaLuc, Id
)
DELETE n
OUTPUT DELETED.Id
FROM dbo.NhatKy AS n
JOIN CanXoa AS c
    ON c.Id = n.Id;
~~~

Selection ordering sits in `SELECT TOP ... ORDER BY`, not on a bare `DELETE TOP (100)`.

### 18.3. READPAST and UPDLOCK

SQL Server offers lock hints such as:

- `UPDLOCK`: requests update locks in appropriate contexts;
- `READPAST`: skips locked rows instead of waiting, subject to isolation and lock-mode rules;
- `ROWLOCK`: hints lock granularity, **without guaranteeing** every lock stays a row lock.

Design example:

~~~sql
;WITH UngVien AS (
    SELECT TOP (20) Id
    FROM dbo.YeuCau WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE TrangThai = N'CHO_XU_LY'
    ORDER BY TaoLuc, Id
)
UPDATE y
SET TrangThai = N'DANG_XU_LY'
OUTPUT INSERTED.Id
FROM dbo.YeuCau AS y
JOIN UngVien AS u
    ON u.Id = y.Id;
~~~

**Use these hints only when you understand the exact isolation level and SQL Server version.** `READPAST` has restrictions under settings like `READ_COMMITTED_SNAPSHOT` and is not identical to PostgreSQL `SKIP LOCKED`. And whenever skipping locked rows, **never use a one-way cursor that forgets to revisit skipped rows**.

## 19. Oracle: Bounding Candidates via Subquery/ROWID

Oracle Database does not use PostgreSQL's `DELETE ... USING ... LIMIT N`. A standard pattern is **selecting up to N ordered ROWIDs of eligible rows**, then deleting those exact ROWIDs.

Oracle example with table `NHAT_KY` and bind variables `:cutoff`, `:batch_size`:

~~~sql
DELETE FROM nhat_ky n
WHERE n.ROWID IN (
    SELECT rid
    FROM (
        SELECT ROWID AS rid
        FROM nhat_ky
        WHERE to_chuc_id = 10
          AND xay_ra_luc < :cutoff
          AND giu_lai = 0
        ORDER BY xay_ra_luc, id
    )
    WHERE ROWNUM <= :batch_size
);
~~~

Here:

1. The innermost query with `ORDER BY` orders candidate ROWIDs;
2. `ROWNUM <= :batch_size` in the outer wrapper caps the ordered slice;
3. `DELETE` removes the rows matching those ROWIDs.

**ROWID** is an Oracle physical/table-context row locator, not a long-lived business key to store externally. Check ROWID applicability when row movement, IOTs, views, partitions, or special storage structures are involved.

### 19.1. Similarly for UPDATE

~~~sql
UPDATE yeu_cau y
SET trang_thai = 'DANG_XU_LY'
WHERE y.ROWID IN (
    SELECT rid
    FROM (
        SELECT ROWID AS rid
        FROM yeu_cau
        WHERE to_chuc_id = 10
          AND trang_thai = 'CHO_XU_LY'
        ORDER BY tao_luc, id
    )
    WHERE ROWNUM <= :batch_size
);
~~~

This illustrates **candidate-set bounding**, not multi-worker concurrency safety. For Oracle queue processing, you can use a `SELECT ... FOR UPDATE SKIP LOCKED` cursor and fetch batches in PL/SQL/app code, checking rules on **combining row limiting with FOR UPDATE**: not every `FETCH FIRST`, `ROWNUM`, and `FOR UPDATE` combination is valid.

### 19.2. Oracle and RETURNING

Oracle provides `RETURNING ... INTO` with PL/SQL or output bind variables, plus bulk collection clauses in PL/SQL. It does not behave like PostgreSQL's `RETURNING id` result set in all contexts.

For large jobs tracking progress, store **processed business IDs/keys** in a job-control table within the batch transaction rather than persisting ROWIDs as long-term checkpoints.

## 20. SQLite: Select Keys Then UPDATE/DELETE

SQLite supports `ORDER BY`/`LIMIT` directly in `UPDATE`/`DELETE` **only when compiled with `SQLITE_ENABLE_UPDATE_DELETE_LIMIT`**. Never assume every embedded SQLite build has this flag enabled.

Subquery pattern selecting ordered IDs:

~~~sql
-- SQLite: assumes table yeu_cau has primary key id.
UPDATE yeu_cau
SET trang_thai = 'DANG_XU_LY'
WHERE id IN (
    SELECT id
    FROM yeu_cau
    WHERE trang_thai = 'CHO_XU_LY'
    ORDER BY tao_luc, id
    LIMIT 100
);
~~~

For deletion:

~~~sql
DELETE FROM nhat_ky
WHERE id IN (
    SELECT id
    FROM nhat_ky
    WHERE xay_ra_luc < '2026-10-01'
    ORDER BY xay_ra_luc, id
    LIMIT 100
);
~~~

These patterns still require **complete business predicates**: organization, retention hold flag, status, cutoff, and unique keys. SQLite's concurrency model differs from PostgreSQL/MySQL/SQL Server—typically allowing one writer at a time under its transaction/journal modes—so never copy `SKIP LOCKED` into SQLite.

SQLite 3.35+ supports `RETURNING` in `UPDATE`/`DELETE`, subject to restrictions on output order and using DML RETURNING inside subqueries.

## 21. Dialect Differences Summary

| DBMS | Bounding Batch UPDATE/DELETE | Selection Order | Multi-Worker Coordination |
| --- | --- | --- | --- |
| **PostgreSQL** | Select IDs in CTE/subquery with `LIMIT`, then DML | `ORDER BY` in candidate CTE | `FOR UPDATE SKIP LOCKED`, transactions, retries |
| **MySQL** | Single-table `UPDATE/DELETE ... ORDER BY ... LIMIT N` | `ORDER BY` inside single-table DML | InnoDB row locking, `SELECT ... FOR UPDATE`, `SKIP LOCKED` by version |
| **SQL Server** | `TOP (N)` or CTE selecting `TOP (N)` | `ORDER BY` in CTE/`TOP` source | Transactions, `UPDLOCK`/`READPAST` per isolation |
| **Oracle** | Subquery selecting `ROWID`/`ID` capped by `ROWNUM`/row limiting | `ORDER BY` inside subquery before cap | `FOR UPDATE SKIP LOCKED` cursor, PL/SQL/app, transactions |
| **SQLite** | Select IDs via `ORDER BY ... LIMIT` subquery; DML LIMIT depends on build flag | Ordering in ID-selection query | SQLite writer locking, transactions/retries |

**Just because a DBMS supports `LIMIT`, `TOP`, or `FETCH FIRST` does not mean it drops straight into the same spot in `UPDATE`/`DELETE`.** Check exact syntax and restrictions for your version.

## 22. Batch Size: Big or Small?

No single batch size fits every system. Numbers like `100`, `500`, or `1000` rows per pass are **starting points for testing**, not rigid rules.

Influencing factors:

- Row width and large columns (JSON, BLOB, TEXT);
- Number of indexes maintained on write;
- Triggers, foreign keys, cascades;
- Disk speed, WAL/redo/undo, replication throughput;
- Concurrent online read/write traffic;
- Contention levels and latency SLAs;
- Maximum allowed transaction duration;
- Rollback/recovery cost and maintenance window bounds.

Operational jobs can **dynamically tune batch size** based on latency and load—shrinking batches when lock waits spike or replica lag exceeds thresholds. Still, changing batch size must never break continuation correctness.

### 22.1. Add Time and Resource Bounds

Alongside rows per batch, set limits on:

- Maximum duration of one batch;
- Maximum duration of the entire job;
- Maximum batches per run;
- Allowed CPU/IO load or replication lag;
- Stop signals or maintenance window cutoffs.

Even with a small batch size, an unindexed query doing a full table scan every pass will remain hugely expensive.

## 23. Indexes Supporting Filters and Ordering

In PostgreSQL, a queue query:

~~~sql
SELECT id
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY'
ORDER BY muc_uu_tien DESC, tao_luc, id
LIMIT 2;
~~~

can be served well by an index matching the prefix:

~~~sql
CREATE INDEX idx_yeu_cau_lo_chon_batch
ON yeu_cau_lo (
    to_chuc_id,
    trang_thai,
    muc_uu_tien DESC,
    tao_luc,
    id
);
~~~

For log cleanup:

~~~sql
CREATE INDEX idx_nhat_ky_lo_retention
ON nhat_ky_lo (to_chuc_id, giu_lai, xay_ra_luc, id);
~~~

Both indexes **illustrate aligning WHERE with ORDER BY**. In production:

- Check existing indexes, value distributions, and statistics;
- Tables with frequent status updates pay **index maintenance overhead**;
- A matching index does not force the optimizer to pick it;
- On tiny sample tables, sequential scans are cheaper than index scans;
- For massive retention jobs, **time-based partitioning** and dropping whole partitions often beats batched DELETEs if policy permits.

### 23.1. Indexes and Number of Locked Rows

`LIMIT N` does not guarantee every engine and isolation level reads or locks strictly N rows. Under complex `WHERE` clauses, `JOIN`s, `SKIP LOCKED`, or `ORDER BY`, the engine may scan and examine many candidates to find N eligible rows.

Measure **actual scanned rows, lock waits, and transaction time**, not just N.

### 23.2. EXPLAIN Only to Inspect the Plan

~~~sql
EXPLAIN
WITH can_xoa AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND NOT giu_lai
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
    ORDER BY xay_ra_luc, id
    LIMIT 3
)
DELETE FROM nhat_ky_lo AS n
USING can_xoa AS c
WHERE n.id = c.id;
~~~

In PostgreSQL, `EXPLAIN` shows the estimated plan. **`EXPLAIN (ANALYZE)` actually executes the DML**, so be careful: running it on live data **modifies or deletes rows**; you can wrap it in a rolled-back transaction in test environments, though out-of-transaction side effects may still persist.

## 24. Deleting Data with Foreign Keys and Cascades

A statement:

~~~sql
DELETE FROM don_hang
WHERE tao_luc < :cutoff;
~~~

can fail if `chi_tiet_don` references `don_hang` with `ON DELETE RESTRICT` or `NO ACTION`. With `ON DELETE CASCADE`, deleting a few parent rows can remove **a huge number of child rows**.

Thus a batch size of `100` on the **parent table** does not mean only `100` total row writes.

### 24.1. Choosing a Relational Cleanup Strategy

You may need to:

- Delete child rows before parent rows per transaction/FK rules;
- Use cascade when business rules and system load permit;
- Archive/anonymize data instead of deleting if retention applies;
- Export history to cold storage before purging;
- Drop/swap partitions by time policy;
- Keep audit records or tombstones per business requirements.

Never "solve" the issue by disabling foreign keys in production just to run DELETE fast.

### 24.2. Soft Delete vs. Hard Delete

Two distinct techniques:

**Soft delete:**

~~~sql
-- Pattern on a hypothetical table having xoa_luc:
UPDATE tai_khoan
SET xoa_luc = CURRENT_TIMESTAMP
WHERE id = :id
  AND xoa_luc IS NULL;
~~~

**Hard delete:**

~~~sql
DELETE FROM tai_khoan
WHERE id = :id;
~~~

Soft delete temporarily hides records, yet rows stay on disk, indexes stay large, and read/auth queries must consistently **exclude soft-deleted rows**. For batched hard deletes, verify permissions, retention rules, and dependent FKs.

## 25. Measuring Progress and Recoverability

A reliable batch job knows **how much it has done** and **where it stopped**.

Commonly recorded metrics:

| Metric | Meaning |
| --- | --- |
| `job_id` | Identifier for a job run |
| `started_at`, `finished_at` | Start and finish timestamps |
| `cutoff` | Fixed data cutoff for the run |
| `batch_size` | Max rows per batch |
| `batch_number` | Number of batches executed |
| `affected_rows` | Rows actually updated/deleted in this batch |
| `total_affected` | Cumulative rows successfully affected |
| `last_key` | Checkpoint when using keyset |
| `duration_ms` | Latency per batch |
| `retry_count` | Error retry count |
| `status` | RUNNING, PAUSED, COMPLETED, FAILED... |

### 25.1. Never Treat In-Memory Variables as Durable Checkpoints

If progress lives only in RAM and the process dies, the job must restart. That is **not necessarily harmful** if each DML pass is idempotent, e.g.:

~~~sql
UPDATE yeu_cau_lo
SET trang_thai = 'DANG_XU_LY'
WHERE trang_thai = 'CHO_XU_LY';
~~~

Rows already transitioned will not be re-claimed by that predicate. By contrast, `so_du = so_du + 100` without a processed marker would **add money a second time** on restart. Non-idempotent operations need stricter protection.

### 25.2. Job Control Table Pattern

~~~sql
-- Suggested model; not mandatory for every batch job.
CREATE TEMP TABLE tien_do_batch (
    job_id TEXT PRIMARY KEY,
    cutoff TIMESTAMPTZ NOT NULL,
    last_id BIGINT,
    total_affected BIGINT NOT NULL DEFAULT 0,
    trang_thai TEXT NOT NULL DEFAULT 'RUNNING',
    cap_nhat_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

For keyset jobs whose checkpoint sits in the same database, update the progress table **inside the same transaction** as the batch DML (when design fits) to avoid "checkpoint advanced without data change."

### 25.3. Monitoring and Alerts

A job running endlessly without SQL errors can still be broken. Monitor:

- Batches repeatedly returning 0 rows while candidates still exist?
- Rows stuck abnormally long in `DANG_XU_LY`?
- Spiking retries or deadlocks?
- Per-batch latency, lock waits, or replica lag breaching thresholds?
- Any tenant starved by priority or SKIP LOCKED?
- Total processed count aligning with expected count under cutoff?

Job completion must tie to a **verifiable definition of processed data**, not just a loop exiting.

## 26. Design Checklist Before Running Production Batches

1. **Are WHERE conditions tight?** Include `to_chuc_id`, status, cutoff, retention hold flags?
2. **Did you preview candidates?** Run `SELECT` with identical predicates to inspect counts and key IDs.
3. **Is the sort key stable?** Unique tie-breaker included? Immune to mutation during update?
4. **What is the continuation strategy?** Re-query remaining eligible rows, or keyset cursor?
5. **What removes rows from the set?** Status transition or physical deletion?
6. **Is OFFSET used anywhere?** Eliminate OFFSET over shrinking sets.
7. **Are there multiple workers?** How are locking/skip-locked, retries, leases, and fairness handled?
8. **Does 0 rows truly mean done?** Could rows be locked or late-committed?
9. **Does each batch run in its own transaction?** COMMIT/ROLLBACK, timeouts, deadlock retries handled?
10. **Is the checkpoint consistent with COMMIT?** Can crashes skip rows?
11. **Are there FKs, cascades, or triggers?** Could one parent row fan out into huge child writes?
12. **Do proper indexes exist?** Avoid full table scans on every pass?
13. **Are batch size and operational limits set?** Time caps and pause support in place?
14. **Are observability and recovery ready?** Audits, totals, error handling, backup/recovery.
15. **Is table-wide atomicity required?** If yes, separate per-batch COMMITs will not satisfy it.

## 27. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| `DELETE` then incrementing `OFFSET` each pass | Remaining set shrinks, rows shift positions | Always pull from top of eligible set or use keyset |
| `UPDATE` modifies column irrelevant to WHERE | Same rows re-selected infinitely | Transition status/flag or advance cursor |
| `LIMIT N` without deterministic ordering | Batch picks arbitrary rows | `ORDER BY` ending in a unique key |
| Assuming RETURNING/OUTPUT order equals processing order | DML does not guarantee candidate order in output | `ORDER BY` when displaying or extracting checkpoints |
| Using `id > last_id` cursor with `SKIP LOCKED` | Locked lower IDs skipped forever | Re-scan eligible set or add revisit mechanism |
| Cursor depends on a column modified by UPDATE | Rows jump across cursor boundary | Use immutable key or staging |
| Recomputing `cutoff = NOW()` on every batch | Job scope slides forward endlessly | Pin cutoff for the job run |
| Treating `0 affected rows` as always done | Could be skip-locked or predicate shifts | Reconcile and retry per policy |
| Using `MAX(id)` as global checkpoint ignoring commit order | ID order is not commit order | Pin scope cleanly or use compensation/re-checks |
| Omitting `to_chuc_id` in WHERE | Mutates other tenants' data | Keep complete tenant/scope predicates |
| Selecting IDs then updating later unlocked | Races and overwrites changed states | Atomic DML / locks / re-checks |
| Holding transaction open during slow API call | Long locks, deadlocks, latency spikes | Short claim, COMMIT, lease, external work outside |
| Queue without leases | Crashed worker leaves rows `DANG_XU_LY` forever | Lease timeout / retry / owner |
| Batching then assuming job-wide atomicity | Each COMMIT exposes intermediate state | Use staging/swap design if atomic cutover needed |
| Deleting parent without checking children | FK errors or massive cascades | Inspect relationships and deletion strategy |
| Using MySQL `UPDATE LIMIT` syntax on PostgreSQL | Different SQL dialect | PostgreSQL selects IDs in a CTE |
| Using SQL Server `UPDATE TOP(N)` for "N oldest" | TOP does not imply order | Use CTE `SELECT TOP ... ORDER BY` |
| Storing Oracle `ROWID` as a durable business key | ROWID is physical/engine-specific | Use PK/business keys for checkpoints |

## 28. Practice Exercises with Solutions

Exercises 1–13 use PostgreSQL and the dataset from section 3 unless noted otherwise. Examples with `BEGIN; ... ROLLBACK;` are for **practicing without persisting changes**; to test an actual loop, manage `COMMIT`s and recreate data as needed.

### Exercise 1. Pick the Two Highest-Priority Requests

**Requirement:** get at most two `CHO_XU_LY` rows for organization 10, highest priority first, earliest timestamp first, lowest ID first.

**Solution:**

~~~sql
SELECT id, muc_uu_tien, tao_luc
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND trang_thai = 'CHO_XU_LY'
ORDER BY muc_uu_tien DESC, tao_luc, id
LIMIT 2;
~~~

Result from base data: **101 and 103**.

### Exercise 2. UPDATE At Most Two Rows in PostgreSQL

**Requirement:** move the two candidates from Exercise 1 to `DANG_XU_LY`, return IDs, without persisting changes.

**Solution:**

~~~sql
BEGIN;

WITH ung_vien AS (
    SELECT id
    FROM yeu_cau_lo
    WHERE to_chuc_id = 10
      AND trang_thai = 'CHO_XU_LY'
    ORDER BY muc_uu_tien DESC, tao_luc, id
    LIMIT 2
    FOR UPDATE SKIP LOCKED
)
UPDATE yeu_cau_lo AS y
SET trang_thai = 'DANG_XU_LY'
FROM ung_vien AS u
WHERE y.id = u.id
RETURNING y.id, y.trang_thai;

ROLLBACK;
~~~

With no other session holding locks, the two updated rows are **101 and 103**. `ROLLBACK` restores them to `CHO_XU_LY`.

### Exercise 3. Delete the Three Oldest Eligible Logs

**Requirement:** delete only organization 10 logs before 10/01, excluding `giu_lai=TRUE`.

**Solution:**

~~~sql
BEGIN;

WITH ung_vien AS (
    SELECT id
    FROM nhat_ky_lo
    WHERE to_chuc_id = 10
      AND xay_ra_luc < TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND giu_lai = FALSE
    ORDER BY xay_ra_luc, id
    LIMIT 3
    FOR UPDATE
)
DELETE FROM nhat_ky_lo AS n
USING ung_vien AS u
WHERE n.id = u.id
RETURNING n.id;

ROLLBACK;
~~~

The three IDs are **201, 202, 204**. ID 203 is retained under hold so it is skipped despite its old timestamp.

### Exercise 4. Why Does OFFSET Skip Rows?

Given six IDs `1,2,3,4,5,6`. After deleting `1,2`, `3,4,5,6` remain. What does the next pass select with `OFFSET 2 LIMIT 2`?

**Solution:** It picks **5,6**, skipping **3,4**. Once DML shrinks the candidate set, never advance OFFSET by deleted count. Re-query from the top of eligible rows or use proper keyset pagination.

### Exercise 5. Count Required Processing Batches

Organization 10 starts with six `CHO_XU_LY` requests. If each batch claims at most two rows with no other workers or new arrivals, how many batches perform updates?

**Solution:** **Three batches** (2 + 2 + 2). One extra query pass returns 0 rows to detect completion when there is no concurrency. With `SKIP LOCKED` and concurrent sessions, 0 rows is not absolute proof of completion.

### Exercise 6. Looping by Remaining Eligibility

**Requirement:** explain why a cursor is unnecessary when batch-updating `CHO_XU_LY` to `DANG_XU_LY`.

**Solution:** After `COMMIT`, transitioned rows **no longer satisfy `WHERE trang_thai='CHO_XU_LY'`**, so the next pass picks remaining waiting rows. Keep the predicate across every pass; if UPDATE only modified an unrelated column without removing rows from the filter set, the same rows would be picked repeatedly.

### Exercise 7. ID-Based Keyset

**Requirement:** write a SELECT fetching up to three rows after ID 103 for organization 10, sorted by ID, without OFFSET.

**Solution:**

~~~sql
SELECT id
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND id > 103
ORDER BY id
LIMIT 3;
~~~

On base data, the IDs are **104, 105, 108** (across all statuses). If only `CHO_XU_LY` rows are wanted, add `AND trang_thai='CHO_XU_LY'`, yielding **105, 108, 109**. Never mix status-filtered and unfiltered expectations.

### Exercise 8. Two-Column Keyset

**Requirement:** continue after `(tao_luc='2026-10-01 08:00:00+07', id=101)` under `ORDER BY tao_luc,id`.

**PostgreSQL Solution:**

~~~sql
SELECT id, tao_luc
FROM yeu_cau_lo
WHERE to_chuc_id = 10
  AND (tao_luc, id) > (
      TIMESTAMPTZ '2026-10-01 08:00:00+07',
      101
  )
ORDER BY tao_luc, id
LIMIT 3;
~~~

The key pair handles **multiple rows sharing a timestamp** using ID as tie-breaker. When filtering for pending items only, include the status predicate.

### Exercise 9. Where Is Cursor + SKIP LOCKED Dangerous?

Suppose ID 101 is locked, a worker claims 102–103 via `SKIP LOCKED`, and saves `last_id=103`. Why is ID 101 at risk of being skipped?

**Solution:** The next pass `WHERE id > 103` never inspects ID 101 again even after it unlocks and still needs processing. Either **re-scan remaining eligible rows** or add a revisit/tracking mechanism for skipped IDs. Never pair a one-way cursor with un-revisited skips.

### Exercise 10. Why Pin the Cutoff?

**Requirement:** an old-log cleanup job runs for 20 minutes. Should it recompute `CURRENT_TIMESTAMP` per batch as its bound, or pin a fixed cutoff?

**Solution:** Usually **pin the cutoff** for the job run, e.g., `2026-10-01 00:00:00+07`. Recomputing cutoff every batch lets the target set drift forward, obscuring **which data period** the job finished. Exact retention rules still come from business policy.

### Exercise 11. SQL Server Has TOP Without Inherent Order

**Requirement:** pick the 100 oldest `CHO_XU_LY` requests in SQL Server to update.

**T-SQL Solution:**

~~~sql
;WITH UngVien AS (
    SELECT TOP (100) Id
    FROM dbo.YeuCau
    WHERE TrangThai = N'CHO_XU_LY'
    ORDER BY TaoLuc, Id
)
UPDATE y
SET TrangThai = N'DANG_XU_LY'
FROM dbo.YeuCau AS y
JOIN UngVien AS u ON u.Id = y.Id;
~~~

`UPDATE TOP(100)` alone does not define which 100 rows are "oldest"; **selecting candidates with ORDER BY** expresses that requirement.

### Exercise 12. Single-Table MySQL

**Requirement:** delete up to 100 oldest logs in MySQL with cutoff and retention hold flag.

**Solution:**

~~~sql
DELETE FROM nhat_ky
WHERE to_chuc_id = 10
  AND xay_ra_luc < '2026-10-01 00:00:00'
  AND giu_lai = 0
ORDER BY xay_ra_luc, id
LIMIT 100;
~~~

This is MySQL **single-table DELETE** syntax. Do not assume PostgreSQL or all MySQL multi-table DELETE forms support the exact same syntax.

### Exercise 13. Oracle Candidate Bounding

**Requirement:** explain how to delete up to 50 rows ordered by `xay_ra_luc,id` in Oracle.

**Solution:** Select ROWIDs of up to 50 rows from an `ORDER BY` subquery, then `DELETE WHERE ROWID IN (...)` as in section 19. Under parallel workers, add proper concurrency and transaction controls; `ROWID` is not a durable business checkpoint.

### Exercise 14. Are Multi-Batch Transactions Globally Atomic?

**Question:** three batches committed sequentially, and the fourth batch fails and rolls back. Do the first three batches automatically roll back?

**Solution:** **No.** Committed batches keep their changes. If business demands "all or nothing," choose a different transaction/deployment architecture; per-batch COMMITs do not provide job-wide atomicity.

### Exercise 15. 0 Rows Returned Under SKIP LOCKED

**Question:** a batch with `FOR UPDATE SKIP LOCKED` returns 0 rows. Can you conclude the queue is empty?

**Solution:** **No.** Qualifying rows may simply be locked, or data may be changing concurrently. Reconcile and distinguish "no work left" from "no available unlocked rows this pass," then retry/backoff per policy.

### Exercise 16. Does Soft Delete Automatically Prevent Re-Processing?

Suppose soft delete runs:

~~~sql
UPDATE tai_khoan
SET xoa_luc = CURRENT_TIMESTAMP
WHERE id IN (SELECT id FROM tai_khoan ORDER BY id LIMIT 100);
~~~

**Question:** If repeated, does it steadily advance across un-deleted accounts?

**Solution:** **Not guaranteed.** Without `WHERE xoa_luc IS NULL`, already-marked rows can still be picked again. Put the "not yet soft-deleted" predicate into **candidate selection and/or DML**, alongside scope and permission checks.

### Exercise 17. Choosing Batch Size

**Question:** Is 1000 rows/batch always better than 100 rows/batch?

**Solution:** **No.** Larger batches reduce loop overhead, yet increase lock duration, WAL volume, replication pressure, rollback cost, and latency; smaller batches lower lock risk, yet increase statement/commit and scan overhead. **Measure on realistic workloads**, enforce time bounds, and monitor metrics.

### Exercise 18. Designing a Safe Log-Purging Workflow

**Requirement:** briefly outline a batched retention job for multi-organization data.

**Suggested Solution:**

1. Pick **one authorized organization/tenant scope**, pin `cutoff`, and enforce `giu_lai`.
2. Preview row count and oldest IDs in that scope with `SELECT`.
3. Select IDs with `ORDER BY xay_ra_luc,id LIMIT N` inside a proper transaction and locking model.
4. `DELETE` the exact candidate ID set, returning deleted IDs if supported and auditing requires it.
5. `COMMIT` per batch, recording cumulative counts, throughput, and errors.
6. Loop over **remaining eligible rows**, never incrementing OFFSET.
7. If `SKIP LOCKED` returns 0 rows, reconcile/wait on locked rows per policy instead of assuming completion.
8. Finish when the finalized scope **has no remaining rows to delete** under consistent checks, then save the job report.

## 29. Strategy Selection Summary

| Scenario | Typically Suitable Continuation | Key Invariant to Ensure |
| --- | --- | --- |
| DELETE expired rows | Loop picking **N remaining eligible rows** | Pin cutoff, preserve predicates, check FKs/locks |
| UPDATE flag `unprocessed` → `processed` | Loop on remaining status/flag | UPDATE removes rows from candidate set |
| Read/write scan on immutable key | Keyset `id > last_id` | Checkpoint only after COMMIT; watch late lower keys |
| Scan on timestamp with ties | Keyset `(timestamp,id) > (last_time,last_id)` | Tie-breaker present; timestamp immutable |
| Multi-worker queue prioritizing throughput | Claim keys via `SKIP LOCKED`, re-scan pending | Retries, leases, fairness, 0 rows ≠ empty |
| Dynamically changing priorities | Each batch picks **highest remaining valid** | Avoid simple cursor over mutable priority |
| Strict sequential ordering required | Single-lane coordination or explicit sequencing | Never expect SKIP LOCKED to enforce FIFO |
| Table-wide all-or-nothing required | Different transaction/staging design | Separate COMMITs are not job-atomic |
| Time-partitioned retention table | Evaluate partition drop/swap | Date scope, FKs, permissions, operational impact |

## 30. Conclusion

Batched `UPDATE` and `DELETE` are indispensable for **large tables, queues, and recurring maintenance jobs**. Yet capping at `N` rows is only step one; a reliable pipeline coordinates:

1. **Right filter predicates:** targeting the exact organization, status, cutoff, and authorized rows.
2. **Deterministic ordering:** business-aligned `ORDER BY` with a unique tie-breaker.
3. **Sound continuation:** either looping over remaining eligible rows or keyset pagination on stable keys; never `OFFSET` over mutating sets.
4. **Disciplined transactions:** clear commit, rollback, and retry boundaries per batch; never confuse single-DML success with job success.
5. **Controlled concurrency:** row locks, `SKIP LOCKED`/equivalents where appropriate, plus handling skips and crashed workers.
6. **Reliable stopping rules:** 0 returned rows can mean finished, or simply no unlocked rows available right now.
7. **Observability and recovery:** track cutoffs, checkpoints, affected counts, errors, and progress; tune empirically and keep data safe.

**Core takeaway:** never ask only "how do I UPDATE/DELETE 1000 rows at a time?" Ask **"which 1000 rows, in what order, where do I resume after this batch, and if an error or concurrent session occurs, which rows could be missed?"** Answering those four questions is the foundation of accurate, resilient, production-ready batch SQL.

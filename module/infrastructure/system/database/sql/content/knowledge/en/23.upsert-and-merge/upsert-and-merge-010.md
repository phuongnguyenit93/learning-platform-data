# Idempotent Synchronization and Source-to-Target Reconciliation

## 1. Real-World Scenario: The Same Data Batch Arrives Again

A retail sales system receives product data from an inventory management system. Every few minutes, the source sends a **batch** containing new or recently modified products. The sync service writes those records into the product table on the target system.

It sounds straightforward:

```text
Source system
    │
    ├─ Batch B17: A01, B02, C03, E05, F06
    │
    ▼
Source validation & filtering
    │
    ▼
UPSERT / MERGE
    │
    ▼
Target product table
```

Yet during implementation, a series of questions emerge:

- Batch `B17` finished running, but the app lost connection before receiving confirmation. Is it safe to **re-run B17**?
- The source sent **multiple records for the same key** within one batch. Which record wins?
- An older record arrived after a newer record. How do we prevent **overwriting newer data with stale data**?
- The source sent 5 products while the target holds 6. Should we **delete the product missing from the batch**?
- The `UPSERT` succeeded. How do we verify **source and target agree** under the sync rules?
- Two workers sync the same product concurrently. Are unique keys and transactions enough?
- `MERGE` returns an affected row count. Does that number prove **every target row is right**?

This lesson answers these questions with a reproducible workflow in **PostgreSQL**, then compares against **SQL Server, Oracle, MySQL, and SQLite**.

The focus is **idempotent synchronization** and **source–target reconciliation**. `UPSERT` and `MERGE` are execution tools; correctness also depends on keys, version ordering, data scope, transactions, and outcome verification.

---

## 2. Terminology and Shared Goals

| Term | Meaning in This Lesson |
| --- | --- |
| **Source** | Changes or snapshots sent by the upstream system |
| **Target** | Destination table read by application queries |
| **Batch** | A group of records transmitted and processed together |
| **Business key** | Key identifying a business entity, e.g., `sku` |
| **Upsert** | Update if key exists, insert if absent, per defined conditions |
| **MERGE** | SQL statement matching source and target and choosing actions like UPDATE/INSERT, sometimes DELETE |
| **Idempotent** | Reapplying the exact same input causes no further state change on target after the first successful run |
| **Deduplication** | Picking exactly one meaningful source record per target key within an upsert |
| **Source version** | Ordering metadata for upstream changes, e.g., monotonically increasing per-key version |
| **Stale event** | Source record with an older version than what the target already holds |
| **Reconciliation** | Comparing expected state against actual state to spot missing, extra, or mismatched values |
| **Delta feed** | Source sends only changed records |
| **Full snapshot** | Source guarantees all keys within a scope at a point in time are included |
| **Tombstone** | Record representing deletion, carrying key and version to prevent stale data resurrection |
| **Watermark** | Processed event/batch/offset marker used to resume syncing per policy |

### 2.1. Mathematical View of "Unchanged on Replay"

Let `T` be target state, `S` be the normalized source batch, and `F(T,S)` be the sync operation.

We want:

\[
F(F(T,S),S)=F(T,S).
\]

Meaning **running the same batch twice yields the same final state as running it once**.

Still, define clearly what is being compared:

- Comparing business columns alone may match across two runs.
- If every run rewrites `updated_at = NOW()` or inserts a fresh audit row, **overall state still mutates**.
- If emails, webhooks, or external events fire on every run, the sync is **not idempotent system-wide** even if the product table looks identical.

Thus, idempotency operates at multiple layers: **business values**, **metadata**, **audit/events**, and **side effects**.

## 3. How Do UPSERT and MERGE Differ From "UPDATE Then INSERT"?

A natural sync pattern is:

```text
If key exists in target:
    UPDATE
If key does not exist:
    INSERT
```

However, checking existence and writing in **two separate SQL statements** invites races:

1. Worker A checks `sku='E05'` and finds nothing.
2. Worker B also observes `E05` absent.
3. Both attempt `INSERT`.
4. One worker fails with a unique key violation—or creates duplicate data if the table lacks a unique constraint.

**UPSERT** combines insert/update logic around a conflict constraint, e.g., in PostgreSQL:

```sql
INSERT INTO target (...)
VALUES (...)
ON CONFLICT (sku)
DO UPDATE SET ...;
```

**MERGE** matches an entire source set against a target table:

```sql
MERGE INTO target AS t
USING source AS s
ON t.sku = s.sku
WHEN MATCHED THEN
    UPDATE SET ...
WHEN NOT MATCHED THEN
    INSERT (...) VALUES (...);
```

Neither construct **automatically resolves** duplicate source rows, out-of-order versions, delete events, or data reconciliation.

### 3.1. Foundational Rule

**The target table must enforce a unique or primary key constraint on the sync key.**

If `sku` identifies a product, declare:

```sql
sku TEXT PRIMARY KEY
```

or an equivalent unique constraint. Never trust application SQL alone to stop two rows with the same business key under concurrency.

---

## 4. Distinguishing Delta Batches From Full Snapshots Before Syncing

This decision directly affects whether records get deleted.

### 4.1. Delta Feed

The source states:

> "These are the products that changed since checkpoint X."

If the target holds a product **absent from the batch**, we **do not know** whether it was deleted or simply **unchanged**.

With a delta feed, typically:

- Key present in source → insert/update/delete per event.
- Key present only in target → **keep as is**.
- To delete → source must emit an **explicit delete event**, usually versioned.

### 4.2. Full Snapshot

The source states:

> "These are **all** products belonging to store X as of cutoff Y."

In this case, target-only keys **can** be candidates for deletion or deactivation, **but only within the scope confirmed complete**.

If a snapshot arrives truncated, `WHEN NOT MATCHED BY SOURCE THEN DELETE` wipes out valid data en masse.

### 4.3. Comparison

| Situation | Delta Feed | Verified Full Snapshot |
| --- | --- | --- |
| Key in source, absent from target | INSERT | INSERT |
| Key in both, source newer | UPDATE | UPDATE |
| Key in both, source older | Skip or flag conflict per policy | Check snapshot/version; never blindly overwrite |
| Key only in target | **Keep as is** | Can delete/deactivate within verified scope |
| Batch truncated due to transfer error | Process only valid received subset, track offsets | **Must not** treat as a complete snapshot |

The main dataset in this lesson is a **delta batch**, not a full snapshot.

---

## 5. Creating the Target Table in PostgreSQL

Create the products table in a **dedicated practice database**:

```sql
CREATE TABLE demo_catalog (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 0)
);
```

Columns:

- `sku`: unique business key.
- `product_name`, `price`, `available_qty`: business attributes to sync.
- `source_version`: change version supplied by the source system.

**Important assumption:** `source_version` increases monotonically **per SKU** whenever business data changes. If the source only provides unreliable timestamps, resets versions, or emits differing payloads at the same version, you need a different ordering mechanism or extra conflict rules.

### 5.1. Target Data Before Synchronization

```sql
INSERT INTO demo_catalog (
    sku, product_name, price, available_qty, source_version
)
VALUES
    ('A01', 'Coffee', 120.00, 10, 5),
    ('B02', 'Tea',     80.00, 20, 3),
    ('C03', 'Pastry',  45.00,  0, 7),
    ('D04', 'Milk',    35.00, 15, 2);
```

Initial table:

| sku | product_name | price | available_qty | source_version |
| --- | --- | ---: | ---: | ---: |
| A01 | Coffee | 120 | 10 | 5 |
| B02 | Tea | 80 | 20 | 3 |
| C03 | Pastry | 45 | 0 | 7 |
| D04 | Milk | 35 | 15 | 2 |

There are **4 products in target**.

## 6. Creating a Staging Table for the Source Batch

Never upsert rows straight from a file or queue without validating data and checking duplicate keys.

Create staging:

```sql
CREATE TABLE demo_source_stage (
    ingest_seq BIGINT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 0)
);
```

Load batch `B17`:

```sql
INSERT INTO demo_source_stage (
    ingest_seq,
    batch_id,
    sku,
    product_name,
    price,
    available_qty,
    source_version
)
VALUES
    (1, 'B17', 'A01', 'Coffee',    125, 12, 6),
    (2, 'B17', 'B02', 'Tea',        80, 20, 3),
    (3, 'B17', 'C03', 'Pastry',     50,  2, 6),
    (4, 'B17', 'E05', 'Juice',      99,  3, 1),
    (5, 'B17', 'E05', 'Juice',     100,  4, 2),
    (6, 'B17', 'F06', 'Chocolate',  70,  5, 1),
    (7, 'B17', 'A01', 'Coffee',    125, 12, 6),
    (8, 'B17', 'A01', 'Coffee',    130,  9, 4);
```

### 6.1. Inspecting the Eight Source Rows

| ingest_seq | sku | source_version | price | available_qty | Notes |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | A01 | 6 | 125 | 12 | Newer version than target |
| 2 | B02 | 3 | 80 | 20 | Identical to target |
| 3 | C03 | 6 | 50 | 2 | Older than version 7 in target |
| 4 | E05 | 1 | 99 | 3 | Older version of a new product |
| 5 | E05 | 2 | 100 | 4 | Latest version of E05 |
| 6 | F06 | 1 | 70 | 5 | Product not yet in target |
| 7 | A01 | 6 | 125 | 12 | Exact duplicate of version 6 payload |
| 8 | A01 | 4 | 130 | 9 | Stale A01 event arriving late |

There are **8 source rows** yet only **5 distinct SKUs**: `A01`, `B02`, `C03`, `E05`, `F06`.

Target has `D04` while `B17` omits `D04`. Because this is a **delta batch**, `D04` must remain intact.

### 6.2. Expected Target State After Processing B17

| sku | Expected Action | Price Before | Price After | Version After |
| --- | --- | ---: | ---: | ---: |
| A01 | UPDATE | 120 | 125 | 6 |
| B02 | Skip — equal version, identical payload | 80 | 80 | 3 |
| C03 | Skip — source v6 older than target v7 | 45 | 45 | 7 |
| D04 | Keep — absent from delta batch | 35 | 35 | 2 |
| E05 | INSERT version 2 | Absent | 100 | 2 |
| F06 | INSERT | Absent | 70 | 1 |

Summary:

- **1 UPDATE**: A01.
- **2 INSERTs**: E05, F06.
- **2 source keys requiring no write**: B02 and C03.
- **1 target-only key preserved**: D04.
- Target row count: **4 → 6**.

We must verify every one of these outcomes, not just check that SQL "ran without error".

---

## 7. Step 1 — Inspect Source Data Before Upsert

For batch `B17`, count raw rows vs. distinct keys:

```sql
SELECT
    batch_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT sku) AS distinct_skus
FROM demo_source_stage
WHERE batch_id = 'B17'
GROUP BY batch_id;
```

Result:

| batch_id | raw_rows | distinct_skus |
| --- | ---: | ---: |
| B17 | 8 | 5 |

**Eight rows must not be read as eight SKUs to upsert.**

### 7.1. Listing Duplicate Keys

```sql
SELECT
    sku,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT source_version) AS distinct_versions
FROM demo_source_stage
WHERE batch_id = 'B17'
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY sku;
```

Result:

| sku | source_rows | distinct_versions |
| --- | ---: | ---: |
| A01 | 3 | 2 |
| E05 | 2 | 2 |

### 7.2. Same Key and Version with Differing Payloads

A source could send:

```text
SKU=A01, version=6, price=125
SKU=A01, version=6, price=999
```

No rule in `ON CONFLICT` automatically knows which price is right.

Assuming **same key + same version must share identical payload**, check:

```sql
SELECT
    batch_id,
    sku,
    source_version,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT ROW(
        product_name,
        price,
        available_qty
    )) AS distinct_payloads
FROM demo_source_stage
WHERE batch_id = 'B17'
GROUP BY batch_id, sku, source_version
HAVING COUNT(DISTINCT ROW(
    product_name,
    price,
    available_qty
)) > 1;
```

The sample dataset returns **0 rows**: both A01 version 6 rows match.

If this query returns rows, **quarantine or reject the batch** per data policy; never arbitrarily pick the later row to mask a version conflict.

### 7.3. Checking Other Constraints

Depending on business rules, also check:

- Blank or whitespace-only `sku`.
- Out-of-range prices or quantities.
- Inconsistent currency codes or units of measure.
- Whether SKU has been mapped to canonical form.
- Whether product name exceeds target column limits.
- Whether source belongs to the right tenant/store.
- Whether the batch includes all expected pages/messages per manifest metadata.

Database `NOT NULL`, `CHECK`, and `PRIMARY KEY` constraints are the **last line of defense**, not a replacement for full business validation.

## 8. Step 2 — Select One Source Row per Key

A common pattern uses `ROW_NUMBER`:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY
                s.source_version DESC,
                s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
)
SELECT
    sku,
    product_name,
    price,
    available_qty,
    source_version,
    ingest_seq
FROM ranked
WHERE rn = 1
ORDER BY sku;
```

Normalized source output:

| sku | product_name | price | available_qty | source_version | ingest_seq |
| --- | --- | ---: | ---: | ---: | ---: |
| A01 | Coffee | 125 | 12 | 6 | 7 |
| B02 | Tea | 80 | 20 | 3 | 2 |
| C03 | Pastry | 50 | 2 | 6 | 3 |
| E05 | Juice | 100 | 4 | 2 | 5 |
| F06 | Chocolate | 70 | 5 | 1 | 6 |

### 8.1. Why ORDER BY source_version Before ingest_seq?

`source_version` represents **business change ordering**. `ingest_seq` is merely staging arrival order.

For A01, row 8 arrived last yet has version **4**, older than version **6** on rows 1 and 7. Picking the largest `ingest_seq` alone would select the **stale record**, rolling price from 125 to 130 and stock from 12 to 9.

### 8.2. Why Keep ingest_seq When Version Already Exists?

If two rows share identical version and payload, picking either leaves business values unchanged. Yet in `ROW_NUMBER`, adding a unique tie-breaker makes selection **deterministic**.

Here `ingest_seq` is not meant to resolve differing payloads at the same version. **The check in section 7.2 must catch those conflicts beforehand.**

### 8.3. When No Reliable source_version Exists

If the source provides no version, you may need:

- A monotonic sequence/offset from an ordered stream.
- Change sequence numbers from CDC.
- Event timestamp plus tie-breaker, **only if** the source guarantees timestamp ordering semantics.
- Entity-specific comparison rules.

The receiver's `ingested_at` is never automatically a business version order: late stale events carry newer ingestion times.

---

## 9. Step 3 — Using PostgreSQL INSERT ... ON CONFLICT DO UPDATE

In PostgreSQL, upsert the deduplicated source:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY
                s.source_version DESC,
                s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
)
INSERT INTO demo_catalog AS t (
    sku,
    product_name,
    price,
    available_qty,
    source_version
)
SELECT
    r.sku,
    r.product_name,
    r.price,
    r.available_qty,
    r.source_version
FROM ranked AS r
WHERE r.rn = 1
ON CONFLICT (sku)
DO UPDATE SET
    product_name = EXCLUDED.product_name,
    price = EXCLUDED.price,
    available_qty = EXCLUDED.available_qty,
    source_version = EXCLUDED.source_version
WHERE t.source_version < EXCLUDED.source_version
RETURNING
    sku,
    product_name,
    price,
    available_qty,
    source_version;
```

This is the lesson's core query. It embeds four safeguards:

1. `ROW_NUMBER()` picks **one row per SKU** in the batch.
2. `ON CONFLICT (sku)` relies on the **target table's unique key**.
3. `WHERE t.source_version < EXCLUDED.source_version` permits only **version upgrades**, never rollbacks.
4. `RETURNING` reports rows **actually INSERTed or UPDATEd**.

On the baseline data and batch B17, the query returns **3 rows** (order not guaranteed):

| sku | product_name | price | available_qty | source_version |
| --- | --- | ---: | ---: | ---: |
| A01 | Coffee | 125 | 12 | 6 |
| E05 | Juice | 100 | 4 | 2 |
| F06 | Chocolate | 70 | 5 | 1 |

### 9.1. What Is EXCLUDED?

In PostgreSQL `ON CONFLICT DO UPDATE`, `EXCLUDED` holds the **values of the row proposed for INSERT** that hit a key collision.

For example:

```sql
price = EXCLUDED.price
```

reads the price from the incoming row being upserted, not the old price in `demo_catalog`.

### 9.2. What Is t.source_version?

Alias `t` refers to the target table:

```sql
INSERT INTO demo_catalog AS t ...
```

In:

```sql
WHERE t.source_version < EXCLUDED.source_version
```

- `t.source_version`: version **currently stored in target**.
- `EXCLUDED.source_version`: version of the **proposed source row**.

For A01: `5 < 6` → UPDATE.

For B02: `3 < 3` is false → skip.

For C03: `7 < 6` is false → keep version 7 in target.

### 9.3. Why Are B02/C03 Absent From RETURNING?

Rows hitting a conflict that **fail DO UPDATE's WHERE condition** are not updated and **do not appear in the RETURNING result set**.

Having three rows in `RETURNING` **does not mean the source had only three SKUs**. The prepared batch had five SKUs; two were excluded from writes by the version rule.

### 9.4. How Are New Rows INSERTed?

E05 and F06 do not exist in target yet, so they take the **INSERT** branch and never evaluate `DO UPDATE`'s `WHERE` clause (which applies only on conflict).

**Note:** a brand-new record from source still requires validation, especially when tombstones or global versions exist; "absent from the live table" does not always mean "never existed before".

## 10. Target State After the First Sync

After section 9's upsert commits successfully:

```sql
SELECT
    sku,
    product_name,
    price,
    available_qty,
    source_version
FROM demo_catalog
ORDER BY sku;
```

must return:

| sku | product_name | price | available_qty | source_version |
| --- | --- | ---: | ---: | ---: |
| A01 | Coffee | 125 | 12 | 6 |
| B02 | Tea | 80 | 20 | 3 |
| C03 | Pastry | 45 | 0 | 7 |
| D04 | Milk | 35 | 15 | 2 |
| E05 | Juice | 100 | 4 | 2 |
| F06 | Chocolate | 70 | 5 | 1 |

Total: **6 rows**.

Notice three details:

- C03 keeps `price=45` despite the batch carrying `price=50`, because target has a newer version.
- D04 remains even though absent from the batch, because the batch is a **delta**.
- E05 receives version **2**, not version 1, because the source was deduplicated beforehand.

---

## 11. Re-Running B17: The Idempotency Test

Suppose the sync service times out after the first upsert. Unsure whether the client received confirmation, the system redelivers **the exact same batch B17**.

We execute the **exact SQL from section 9** again on the already-synced target table.

On the second run:

- A01 target v6, source v6 → no UPDATE.
- B02 target v3, source v3 → no UPDATE.
- C03 target v7, source v6 → no UPDATE.
- E05 target v2, source v2 → no UPDATE.
- F06 target v1, source v1 → no UPDATE.

**Result:** `RETURNING` yields **0 rows** and target state stays identical.

This verifies the invariant:

\[
F(F(T,B17),B17)=F(T,B17).
\]

### 11.1. Returning 0 Rows on Replay Is a Good Outcome

In an **at-least-once** delivery pipeline, replays are expected. When reapplying the same batch yields 0 rows and target data is already accurate, that is an **expected no-op**, not an automatic error.

However, 0 rows can also happen because source data was all stale, a condition was wrong, or the wrong batch ran. Always combine with **state reconciliation** to tell them apart.

### 11.2. Why Not SET updated_at = NOW() on Every Run?

An unguarded upsert:

```sql
ON CONFLICT (sku) DO UPDATE SET
    price = EXCLUDED.price,
    synced_at = CURRENT_TIMESTAMP
```

updates `synced_at` on **every replay**, even when `price` never changed.

If idempotency covers the whole row, avoid rewriting metadata on no-op replays. You can:

- Update only when `source_version` increases.
- Or update only when payload columns actually change.
- Or separate "last batch seen" metadata from "business record modified" metadata.

**Distinction:** a batch `last_seen_at` heartbeat may intentionally update on every observation; in that case it is **excluded from idempotency comparisons** and documented explicitly.

## 12. Equal Version With Differing Payload

The predicate:

```sql
WHERE t.source_version < EXCLUDED.source_version
```

skips equal-version records.

Yet if the source sends:

```text
Target: A01 version 6, price 125
Source: A01 version 6, price 999
```

it gets **skipped**, even though values differ.

This is not always acceptable. When **`source_version` tracks content versions**, differing payloads at the same version indicate a **data contract violation**.

### 12.1. Checking Equal-Version Conflicts Between Source and Target

Using the normalized source:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY
                s.source_version DESC,
                s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT
    s.sku,
    s.source_version,
    t.source_version AS target_version,
    s.product_name AS source_name,
    t.product_name AS target_name,
    s.price AS source_price,
    t.price AS target_price
FROM chosen AS s
JOIN demo_catalog AS t
    ON t.sku = s.sku
WHERE s.source_version = t.source_version
  AND ROW(
      s.product_name,
      s.price,
      s.available_qty
  ) IS DISTINCT FROM ROW(
      t.product_name,
      t.price,
      t.available_qty
  )
ORDER BY s.sku;
```

After a clean sync, this returns **0 rows**.

If rows appear, never silently bump versions or overwrite: establish which system is **source of truth**, whether versions are trustworthy, and whether to raise a data error.

### 12.2. NULL-Safe Comparison

PostgreSQL `IS DISTINCT FROM` handles `NULL` cleanly, unlike `<>` which evaluates to `UNKNOWN` when either side is `NULL`.

For multiple columns, `ROW(...) IS DISTINCT FROM ROW(...)` is concise. Ensure column types align; JSON, floating-point values, normalized vs. raw strings, or complex types may require custom comparison rules.

---

## 13. Stale Versions Arriving After Newer Versions

Record C03 in batch `B17` has:

```text
Source: version 6, price 50, quantity 2
Target: version 7, price 45, quantity 0
```

With a blind upsert:

```sql
ON CONFLICT (sku) DO UPDATE SET
    price = EXCLUDED.price,
    available_qty = EXCLUDED.available_qty,
    source_version = EXCLUDED.source_version
```

C03 would **regress** back to version 6.

The guard:

```sql
WHERE t.source_version < EXCLUDED.source_version
```

prevents regression when versions are meaningful and monotonic.

### 13.1. Timestamps Are Not Always Enough to Replace Versions

If you rely on:

```sql
WHERE t.updated_at < EXCLUDED.updated_at
```

and `updated_at` comes from multiple machines with clock skew, stale events can masquerade as newer.

When ordering relies on timestamps, verify:

- Was it generated at origin or at receipt?
- Is ordering guaranteed under concurrency?
- Is precision fine enough to distinguish consecutive edits?
- Can two differing payloads share the exact same timestamp?

A per-key change sequence **assigned at the origin** is usually far easier to reason about than arbitrary receipt timestamps.

### 13.2. Versions Increase per Key, Not Globally

A01 version 6 and E05 version 2 do not mean A01 is "newer than E05" system-wide. Compare versions **only between records of the same business key**, unless the source explicitly publishes a global sequence contract.

## 14. Harder Problem: Deleting a Record and Having an Old Event Reappear

Suppose product E05 is deleted at version 4:

```sql
DELETE FROM demo_catalog
WHERE sku = 'E05';
```

Later, an old batch containing E05 version 2 replays.

Because **E05 no longer exists in target**, `INSERT ... ON CONFLICT` **INSERTs E05 version 2**. The deleted product **resurrects**.

The version condition inside `DO UPDATE` cannot help when **there is no existing row to conflict with**.

### 14.1. What Do Tombstones Solve?

Instead of erasing every trace, retain a row containing:

```text
sku = E05
source_version = 4
is_deleted = TRUE
```

When E05 version 2 replays, target still holds version 4 so the stale event is skipped.

If the source later emits E05 version 5 with a "restore/relist" event, the system can accept it under defined policy.

### 14.2. Adding Tombstones to the Schema

Structural example:

```sql
CREATE TABLE demo_catalog_with_tombstones (
    sku TEXT PRIMARY KEY,
    product_name TEXT,
    price NUMERIC(10,2),
    available_qty INTEGER,
    source_version BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMP
);
```

An event handler updates `is_deleted` and `source_version` **when incoming version is greater**.

Note that a deleted event may omit `product_name`, `price`, or `available_qty`. Design schema and validation to handle **delete event payloads** cleanly rather than forcing deletes to carry live product attributes.

### 14.3. How Long Should Tombstones Be Kept?

There is no one-size-fits-all retention period:

- If stale events can replay indefinitely, purging tombstones too early causes resurrection.
- If the system enforces a watermark/retention horizon guaranteeing no pre-cutoff replays, tombstones older than the cutoff can be pruned safely.
- If privacy laws require erasing personal data, tombstone retention must balance replay protection against legal erasure rules.

**Key point:** Idempotency of **INSERT/UPDATE** does not automatically guarantee idempotency across **INSERT–DELETE–replay sequences**.

---

## 15. Source–Target Reconciliation Must Start From a Contract

After upserting, many developers write:

```sql
SELECT COUNT(*) FROM demo_source_stage;
SELECT COUNT(*) FROM demo_catalog;
```

and compare the two totals. That usually compares **the wrong grain**:

- Staging has **8 rows**, yet 5 keys.
- Target has **6 keys**, since D04 is absent from the delta.
- C03 has an older source version than target, so it **should not** match source's payload.
- Only **3** rows were actually written on the first run.

Hence there is no "`COUNT(source) = COUNT(target)`" invariant for this delta batch.

### 15.1. Reconciling Under Version Policy

For every normalized source key:

1. **Target missing key:** post-sync error if the valid source row should have INSERTed.
2. **Target version lower than source:** sync bug or unapplied batch.
3. **Target version equals source yet payload differs:** data conflict.
4. **Target version equals source and payload matches:** reconciled match.
5. **Target version higher than source:** expected **TARGET_NEWER** under stale-skipping policy.

Target-only keys in a **delta batch** are normally **TARGET_ONLY_EXPECTED**, neither an error nor a deletion candidate.

### 15.2. Distinguishing Two Questions

- **"Did the batch apply properly?"** → Reconcile by version and delta rules.
- **"Are source and target globally identical?"** → Requires a **consistent full snapshot** or point-in-time full query against the source.

Never use delta-batch verification to claim two systems are globally identical.

## 16. Classifying Discrepancies for Each Batch Key

The PostgreSQL query below reuses deduplication logic and classifies each source SKU:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY
                s.source_version DESC,
                s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT
        sku,
        product_name,
        price,
        available_qty,
        source_version
    FROM ranked
    WHERE rn = 1
)
SELECT
    s.sku,
    s.source_version AS source_version,
    t.source_version AS target_version,
    CASE
        WHEN t.sku IS NULL
            THEN 'MISSING_TARGET'
        WHEN t.source_version < s.source_version
            THEN 'TARGET_STALE'
        WHEN t.source_version > s.source_version
            THEN 'TARGET_NEWER'
        WHEN ROW(
            t.product_name, t.price, t.available_qty
        ) IS DISTINCT FROM ROW(
            s.product_name, s.price, s.available_qty
        )
            THEN 'SAME_VERSION_DIFFERENT_DATA'
        ELSE 'MATCH'
    END AS reconciliation_status
FROM chosen AS s
LEFT JOIN demo_catalog AS t
    ON t.sku = s.sku
ORDER BY s.sku;
```

### 16.1. Result After the First Sync

| sku | source_version | target_version | reconciliation_status |
| --- | ---: | ---: | --- |
| A01 | 6 | 6 | MATCH |
| B02 | 3 | 3 | MATCH |
| C03 | 6 | 7 | TARGET_NEWER |
| E05 | 2 | 2 | MATCH |
| F06 | 1 | 1 | MATCH |

**Zero** `MISSING_TARGET`, `TARGET_STALE`, or `SAME_VERSION_DIFFERENT_DATA`.

### 16.2. Why Is TARGET_NEWER Not Necessarily an Error?

C03 already held version 7 before B17 ran, while B17 sent version 6. Under our contract, **target newer than source** is normal when events arrive out of order.

If business logic expects target to match an exact point-in-time full snapshot, interpretation differs. Define **whether target or source holds version authority** and the observation scope beforehand.

### 16.3. Which Statuses Should Alert?

Under this policy, alert-worthy statuses are:

- `MISSING_TARGET`.
- `TARGET_STALE`.
- `SAME_VERSION_DIFFERENT_DATA`.

`TARGET_NEWER` can be logged as a **stale source event**, rather than treated as an error by itself.

## 17. Reconciling Target-Only Keys Too

A `LEFT JOIN` from source only sees keys present in the batch. To check **both sides**, use `FULL OUTER JOIN`:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY
                s.source_version DESC,
                s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT
    COALESCE(s.sku, t.sku) AS sku,
    CASE
        WHEN s.sku IS NULL
            THEN 'TARGET_ONLY_EXPECTED_FOR_DELTA'
        WHEN t.sku IS NULL
            THEN 'MISSING_TARGET'
        WHEN t.source_version < s.source_version
            THEN 'TARGET_STALE'
        WHEN t.source_version > s.source_version
            THEN 'TARGET_NEWER'
        WHEN ROW(
            s.product_name, s.price, s.available_qty
        ) IS DISTINCT FROM ROW(
            t.product_name, t.price, t.available_qty
        )
            THEN 'SAME_VERSION_DIFFERENT_DATA'
        ELSE 'MATCH'
    END AS status
FROM chosen AS s
FULL OUTER JOIN demo_catalog AS t
    ON s.sku = t.sku
ORDER BY sku;
```

Post-sync result:

| sku | status |
| --- | --- |
| A01 | MATCH |
| B02 | MATCH |
| C03 | TARGET_NEWER |
| D04 | TARGET_ONLY_EXPECTED_FOR_DELTA |
| E05 | MATCH |
| F06 | MATCH |

**Key point:** `D04` is not flagged as an error. For a delta batch, `D04` is absent simply because no change was sent.

### 17.1. Never Use FULL OUTER JOIN to Drive Unconditional DELETEs

`FULL OUTER JOIN` **observes the relationship between two sets**. Whether `t.sku IS NOT NULL AND s.sku IS NULL` leads to deletion depends on whether the source is a full snapshot or a delta.

A reconciliation query can be syntactically valid SQL yet **violate sync policy** if it turns every target-only row into a delete.

---

## 18. Counting Reconciliation Statuses

In operational dashboards, summarize statuses into metrics:

| Status | Expected Keys After B17 |
| --- | ---: |
| MATCH | 4 |
| TARGET_NEWER | 1 |
| TARGET_ONLY_EXPECTED_FOR_DELTA | 1 |
| MISSING_TARGET | 0 |
| TARGET_STALE | 0 |
| SAME_VERSION_DIFFERENT_DATA | 0 |
| **Total keys in source–target union** | **6** |

To generate counts, wrap section 17's `FULL OUTER JOIN` query in a CTE:

```sql
-- Replace ... with the full classification SELECT from section 17.
WITH reconciliation AS (
    SELECT ...
)
SELECT
    status,
    COUNT(*) AS number_of_keys
FROM reconciliation
GROUP BY status
ORDER BY status;
```

This is a **composition template**, not directly runnable while `...` remains. In production, plug section 17's query into `reconciliation` and run `GROUP BY`.

### 18.1. Why Not Report Only "success = 3"?

`RETURNING` on the first upsert returned **3 rows**. That shows 3 rows were written, yet says nothing about:

- Were source rows skipped due to version?
- Did a new key fail to insert?
- Are there equal-version payload conflicts?
- Should target-only products stay or be deleted?
- Did the source batch contain duplicates or missing items?

A solid sync report separates **raw source rows**, **deduplicated keys**, **INSERT/UPDATE counts**, **no-op/stale counts**, **reconciliation errors**, and **snapshot scope**.

## 19. Reconciling with EXCEPT: When Does It Fit?

PostgreSQL provides the `EXCEPT` set operator:

```sql
SELECT sku, product_name, price, available_qty, source_version
FROM source_snapshot

EXCEPT

SELECT sku, product_name, price, available_qty, source_version
FROM target_snapshot;
```

This yields tuples present in **source without an exact matching tuple in target**.

Flip directions to inspect the other side:

```sql
SELECT sku, product_name, price, available_qty, source_version
FROM target_snapshot

EXCEPT

SELECT sku, product_name, price, available_qty, source_version
FROM source_snapshot;
```

### 19.1. EXCEPT Must Run Bidirectionally

Running only `source EXCEPT target` reveals source rows missing/differing in target, yet **misses extra rows sitting only in target**.

To prove two sets are equal, both set differences must be empty over **identical column schemas, identical scopes, and identical snapshots**.

### 19.2. Delta B17 Cannot Be Compared Directly Against the Whole Target via EXCEPT

Comparing B17's five SKUs against the six target SKUs after upsert:

- D04 is target-only, which is **valid**.
- C03 is v6 in source and v7 in target, which is **valid** under version policy.

Thus the two sets are **not equal under absolute value comparison**, even after a perfect sync.

You need a **business-aware reconciliation** like section 16, or a confirmed **full snapshot**, before using `EXCEPT` as an equality test.

### 19.3. EXCEPT and Duplicate Rows

Standard `EXCEPT` uses **set** semantics, deduplicating identical result rows. PostgreSQL offers `EXCEPT ALL` to account for multiplicities.

If staging holds two identical rows, `EXCEPT` **hides the duplicate count**. Always verify **key uniqueness and row counts** separately before running set differences.

### 19.4. NULLs in Set Comparisons

Set operators apply distinct equality/grouping rules for `NULL` when matching duplicate rows. Do not assume `NULL = NULL` behaves identically to `WHERE` predicates.

When you need to pinpoint which columns differ, `FULL OUTER JOIN` with `IS DISTINCT FROM` is usually much clearer.

## 20. Column-Level Diffs for Root-Cause Investigation

A `SAME_VERSION_DIFFERENT_DATA` flag helps, yet fixing it requires knowing which column diverged.

In PostgreSQL:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY s.source_version DESC, s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT
    s.sku,
    s.source_version,
    t.source_version AS target_version,
    s.product_name IS DISTINCT FROM t.product_name
        AS name_differs,
    s.price IS DISTINCT FROM t.price
        AS price_differs,
    s.available_qty IS DISTINCT FROM t.available_qty
        AS qty_differs
FROM chosen AS s
JOIN demo_catalog AS t
    ON t.sku = s.sku
WHERE s.source_version = t.source_version
  AND (
      s.product_name IS DISTINCT FROM t.product_name
      OR s.price IS DISTINCT FROM t.price
      OR s.available_qty IS DISTINCT FROM t.available_qty
  )
ORDER BY s.sku;
```

Output is **empty** once batch B17 has synced cleanly.

### 20.1. Currency Values, Floats, and Normalization

This lesson uses `NUMERIC(10,2)` to avoid floating-point issues. In real systems:

- `100.0` and `100.00` represent the same normalized monetary amount.
- Strings may differ in whitespace, Unicode normalization, or casing.
- `NULL` and empty strings may carry distinct meanings.
- Timestamps require aligned timezones and precision.
- JSON needs canonical comparison rules.

Before reconciling source and target, define **equivalent canonicalization functions** for columns rather than relying on raw byte comparisons.

---

## 21. Capturing Before/After Snapshots to Verify Actions

In test environments, you can save a copy of the target table **before upsert** and diff against post-upsert state.

PostgreSQL:

```sql
BEGIN;

CREATE TEMP TABLE demo_catalog_before
ON COMMIT DROP
AS
SELECT *
FROM demo_catalog;

-- Run section 9's UPSERT here.

SELECT
    COALESCE(b.sku, t.sku) AS sku,
    CASE
        WHEN b.sku IS NULL THEN 'INSERT'
        WHEN t.sku IS NULL THEN 'DELETE'
        WHEN ROW(
            b.product_name,
            b.price,
            b.available_qty,
            b.source_version
        ) IS DISTINCT FROM ROW(
            t.product_name,
            t.price,
            t.available_qty,
            t.source_version
        ) THEN 'UPDATE'
        ELSE 'UNCHANGED'
    END AS observed_change
FROM demo_catalog_before AS b
FULL OUTER JOIN demo_catalog AS t
    ON t.sku = b.sku
ORDER BY sku;

ROLLBACK;
```

**Usage:** start from section 5's baseline data, capture `demo_catalog_before`, run the upsert once in the same transaction, then run the diff `SELECT`.

Expected output:

| sku | observed_change |
| --- | --- |
| A01 | UPDATE |
| B02 | UNCHANGED |
| C03 | UNCHANGED |
| D04 | UNCHANGED |
| E05 | INSERT |
| F06 | INSERT |

### 21.1. Why Is This State Reconciliation Rather Than Absolute Auditing?

This method detects **differences between two snapshots**. It does not reveal:

- Whether an UPDATE ran and wrote back identical values.
- Whether a trigger changed and reverted a column.
- Whether another statement in the transaction also touched the row.

Hence `observed_change = UNCHANGED` means **final state equals initial state** across the compared columns, not necessarily that zero physical writes or accesses occurred.

### 21.2. Capture at the Right Moment

To diff **before and after a single run**, capture the snapshot **before** that run. Capturing after upserting and replaying yields all `UNCHANGED`—great for verifying replay idempotency, useless for measuring the first run's changes.

### 21.3. Use Controlled Audit/Event Logs in Production

You need not copy an entire production table just to verify one small batch. Instead:

- Log processed keys and relevant before/after states.
- Use `RETURNING`, `OUTPUT`, or targeted audit triggers.
- Log per batch/key.
- Store snapshots or checksums scoped to the affected partition.

Choose mechanisms suited to system throughput and security requirements.

## 22. PostgreSQL MERGE: Same Problem, Different Expression

PostgreSQL **15 and later** support `MERGE` for applicable scenarios.

With a deduplicated source:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY s.source_version DESC, s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT
        sku,
        product_name,
        price,
        available_qty,
        source_version
    FROM ranked
    WHERE rn = 1
)
MERGE INTO demo_catalog AS t
USING chosen AS s
ON t.sku = s.sku
WHEN MATCHED
     AND s.source_version > t.source_version
THEN UPDATE SET
    product_name = s.product_name,
    price = s.price,
    available_qty = s.available_qty,
    source_version = s.source_version
WHEN NOT MATCHED
THEN INSERT (
    sku, product_name, price, available_qty, source_version
)
VALUES (
    s.sku, s.product_name, s.price,
    s.available_qty, s.source_version
);
```

### 22.1. Two Main Branches

- `WHEN MATCHED ... THEN UPDATE`: key exists in both source and target, **update only if source version is newer**.
- `WHEN NOT MATCHED THEN INSERT`: source key absent from target, insert new row.

There is no branch **deleting target keys absent from source**, because `B17` is a delta batch.

### 22.2. MERGE Is Not Automatically Idempotent

If you omit:

```sql
AND s.source_version > t.source_version
```

re-running `MERGE` overwrites rows with identical values or metadata. If the source carries stale records, it rolls back data.

**Idempotency is a property of your designed logic**, not an automatic property of the `MERGE` keyword.

### 22.3. MERGE and ON CONFLICT Are Not Completely Equivalent

In PostgreSQL, `INSERT ... ON CONFLICT DO UPDATE` relies on a unique constraint with dedicated conflict-handling semantics.

`MERGE` evaluates a join between source and target and selects branches; its behavior under concurrent inserts/unique collisions, restrictions, and DML output capabilities **do not match ON CONFLICT identically**. Never swap one for the other solely because both look like "upsert".

**Check your PostgreSQL version** before using `MERGE ... RETURNING` or action indicators: support and limits evolved across releases. The example above deliberately uses baseline `MERGE` clauses only.

---

## 23. Why Deduplicate Before MERGE?

A classic mistake is feeding all eight raw rows directly:

```sql
MERGE INTO demo_catalog AS t
USING demo_source_stage AS s
ON t.sku = s.sku
WHEN MATCHED THEN UPDATE SET
    price = s.price
WHEN NOT MATCHED THEN INSERT (...) VALUES (...);
```

Source `B17` has three `A01` rows and two `E05` rows. What happens when:

- One target row matches **multiple source rows**?
- A new SKU has **two source rows** both trying to INSERT?

Depending on DBMS, `MERGE` errors for attempting to modify the same target row multiple times, hits unique violations, or exhibits unexpected branch behavior.

### 23.1. Rule to Guarantee Before MERGE

**Each business key in the normalized source corresponds to at most one source row per MERGE.**

Verify with:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.sku
            ORDER BY s.source_version DESC, s.ingest_seq DESC
        ) AS rn
    FROM demo_source_stage AS s
    WHERE s.batch_id = 'B17'
),
chosen AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT sku, COUNT(*) AS n
FROM chosen
GROUP BY sku
HAVING COUNT(*) > 1;
```

Expected output: **0 rows**.

In production, materialize `chosen` into a staging table with **PRIMARY KEY(sku)** or **PRIMARY KEY(batch_id, sku)** so the database enforces this invariant.

### 23.2. Never Use DISTINCT Unconditionally

`SELECT DISTINCT *` only eliminates rows **identical across all selected columns**. If one SKU has two versions or two prices, they remain **two separate rows**.

Deduplication must rely on:

- Business key.
- Event ordering rules.
- Policy for handling differing payloads at equal versions.

`DISTINCT` cannot replace an explicit, explainable latest-record selection policy.

## 24. SQL Server MERGE and OUTPUT $action

SQL Server provides `MERGE` and `OUTPUT` to capture executed DML actions.

Assuming:

- `dbo.demo_catalog`: target table with unique/primary key on `sku`.
- `dbo.demo_stage_unique`: **deduplicated source table**, strictly one row per SKU with `sku`, `product_name`, `price`, `available_qty`, `source_version`.

T-SQL example:

```sql
MERGE dbo.demo_catalog WITH (HOLDLOCK) AS t
USING dbo.demo_stage_unique AS s
ON t.sku = s.sku
WHEN MATCHED
     AND s.source_version > t.source_version
THEN UPDATE SET
    t.product_name = s.product_name,
    t.price = s.price,
    t.available_qty = s.available_qty,
    t.source_version = s.source_version
WHEN NOT MATCHED BY TARGET
THEN INSERT (
    sku, product_name, price, available_qty, source_version
)
VALUES (
    s.sku, s.product_name, s.price,
    s.available_qty, s.source_version
)
OUTPUT
    $action AS merge_action,
    INSERTED.sku AS sku_after,
    DELETED.source_version AS old_version,
    INSERTED.source_version AS new_version;
```

`$action` reports `INSERT`, `UPDATE`, or `DELETE` for executed branches.

With logic matching our sample data, the first run produces:

- `A01` → `UPDATE`, version 5 → 6.
- `E05` → `INSERT`.
- `F06` → `INSERT`.
- B02/C03 skipped, producing no `OUTPUT` row.

### 24.1. Why Is OUTPUT Helpful for Reconciliation?

`OUTPUT` can write into a target log table via `OUTPUT ... INTO` to:

- Count INSERTs, UPDATEs, and DELETEs.
- Record keys and before/after versions.
- Reconcile executed actions against projections.
- Feed an audit step inside the same transaction.

Still, **OUTPUT is not commit proof**. DML rows emit before transaction commit finishes, and triggers can further alter final state.

### 24.2. Never Treat HOLDLOCK as a Cure-All for Contention

`WITH (HOLDLOCK)` helps guard certain match-then-insert races under proper conditions, yet:

- It depends on unique indexes, transactions, and lock scope.
- It can increase lock waits and deadlocks.
- It does not fix duplicate-source bugs or stale events.
- It does not make every `MERGE` deployment safe on every SQL Server version.

In SQL Server, verify **version, patches, and operational guidance**. Many teams prefer separate transactional `UPDATE` and `INSERT` with explicit locking, unique constraints, and retries over `MERGE` for complex concurrent workloads.

### 24.3. Never Add DELETE When the Source Is Only a Delta

Exercise extreme caution with:

```sql
WHEN NOT MATCHED BY SOURCE THEN DELETE
```

In SQL Server, this deletes target rows absent from `USING`. On B17, `D04` would be deleted despite having **zero changes**.

Use this only on a **complete full snapshot** with verified scope, watermark, and safety checks.

---

## 25. SQL Server: Transactional UPDATE Then INSERT

Not every SQL Server team chooses `MERGE`. An alternative:

1. `UPDATE` existing keys where source version is newer.
2. `INSERT` keys not yet present.
3. Combine with **unique constraints**, transactions, concurrency controls, and proper retries.

Illustrative T-SQL pattern with deduplicated `dbo.demo_stage_unique`:

```sql
BEGIN TRANSACTION;

UPDATE t
SET
    t.product_name = s.product_name,
    t.price = s.price,
    t.available_qty = s.available_qty,
    t.source_version = s.source_version
FROM dbo.demo_catalog AS t
JOIN dbo.demo_stage_unique AS s
    ON s.sku = t.sku
WHERE s.source_version > t.source_version;

INSERT INTO dbo.demo_catalog (
    sku, product_name, price, available_qty, source_version
)
SELECT
    s.sku, s.product_name, s.price,
    s.available_qty, s.source_version
FROM dbo.demo_stage_unique AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM dbo.demo_catalog AS t WITH (UPDLOCK, HOLDLOCK)
    WHERE t.sku = s.sku
);

COMMIT TRANSACTION;
```

**Note:** this is a conceptual pattern; production code requires `TRY/CATCH` error handling, `XACT_STATE()` checks, and proper isolation/locking. `UPDLOCK, HOLDLOCK` can guard the absence check when backed by the right index and transaction, though execution plans and deadlock risks still require testing.

### 25.1. Weakness Without Proper Transactions or Locks

Two workers can both observe an absent key and attempt INSERT. The unique constraint blocks duplicates, leaving one worker with a conflict error. The system needs controlled retries so batches are not lost.

### 25.2. Strengths of the Two-Step Pattern

- Separately visible UPDATE and INSERT row counts.
- Independent tuning of locks/predicates per branch.
- Avoids certain `MERGE` caveats/advisories in specific SQL Server setups.

### 25.3. Trade-Off

Both DML statements must be managed as **one transactional unit**; if UPDATE commits or succeeds and INSERT fails while the batch is marked done, target stays incomplete.

---

## 26. Oracle MERGE With Version Guard

Oracle Database provides `MERGE` for source–target synchronization.

Assuming `source_unique` holds one row per SKU:

```sql
MERGE INTO demo_catalog t
USING source_unique s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET
        t.product_name = s.product_name,
        t.price = s.price,
        t.available_qty = s.available_qty,
        t.source_version = s.source_version
    WHERE s.source_version > t.source_version
WHEN NOT MATCHED THEN
    INSERT (
        sku,
        product_name,
        price,
        available_qty,
        source_version
    )
    VALUES (
        s.sku,
        s.product_name,
        s.price,
        s.available_qty,
        s.source_version
    );
```

**Syntax note:** Oracle places the UPDATE branch's `WHERE` predicate **after the SET list** in this MERGE form, unlike `WHEN MATCHED AND ...` in SQL Server and PostgreSQL.

### 26.1. Oracle Requires a Deterministic Source

If one target key matches multiple source rows, Oracle raises errors such as `ORA-30926` when MERGE cannot establish a stable source set. Never rely on "picking an arbitrary source row".

### 26.2. Do Not Update Columns Used in ON

Oracle restricts updating columns referenced in the `ON` condition. In this model, `sku` is the business key and **must not be modified inside MERGE**.

### 26.3. DML Outcomes and Auditing

Capabilities for capturing per-action labels or old/new values directly from `MERGE` vary across DBMSs and Oracle releases. When auditing is needed, use mechanisms supported by your Oracle release, such as triggers, auditing, or transaction logging. Never assume SQL Server's `OUTPUT $action` works in Oracle.

## 27. MySQL: ON DUPLICATE KEY UPDATE and Version Guard Limits

MySQL uses:

```sql
INSERT INTO demo_catalog (
    sku, product_name, price, available_qty, source_version
)
VALUES (
    'A01', 'Coffee', 125, 12, 6
)
ON DUPLICATE KEY UPDATE
    product_name = 'Coffee',
    price = 125,
    available_qty = 12,
    source_version = 6;
```

This illustrative snippet **lacks a version guard**, so **never use it verbatim for idempotent sync** when stale events can arrive.

### 27.1. Cannot Copy PostgreSQL's WHERE Here

MySQL has no direct equivalent to PostgreSQL's:

```sql
ON CONFLICT (...) DO UPDATE SET ...
WHERE target.version < excluded.version
```

In MySQL, you need conditional update expressions—such as `IF(incoming_version > existing_version, incoming_value, existing_value)` per column—or transactional locking with explicit version checks. Watch **column evaluation/assignment order** carefully so version is not updated before other column conditions evaluate.

### 27.2. Multiple Unique Keys Can Trigger Unexpected Collisions

`ON DUPLICATE KEY UPDATE` triggers on any unique/primary key violation. If a table has **multiple unique constraints**, an INSERT may collide on a key other than the sync business key.

Design constraints and conflict rules carefully.

### 27.3. VALUES(col) vs. Row Aliases Across MySQL Versions

Recent MySQL versions changed recommendations for referencing INSERT values inside `ON DUPLICATE KEY UPDATE`; `VALUES(col)` in this context is deprecated in specific MySQL 8.0 releases. For production SQL, use the row-reference syntax supported by your **exact deployed MySQL version**.

### 27.4. REPLACE Is Not Equivalent to UPSERT

MySQL `REPLACE INTO` **deletes the conflicting row and inserts a new row**, affecting:

- Foreign keys and triggers.
- Identity/auto-increment values.
- Audit logs.
- Columns omitted from INSERT.

Never substitute `REPLACE` for `ON DUPLICATE KEY UPDATE` merely because a few columns end up looking similar.

## 28. SQLite: UPSERT With ON CONFLICT and RETURNING

Modern SQLite offers UPSERT syntax close to PostgreSQL:

```sql
INSERT INTO demo_catalog (
    sku,
    product_name,
    price,
    available_qty,
    source_version
)
VALUES (
    'A01',
    'Coffee',
    125,
    12,
    6
)
ON CONFLICT(sku) DO UPDATE SET
    product_name = excluded.product_name,
    price = excluded.price,
    available_qty = excluded.available_qty,
    source_version = excluded.source_version
WHERE excluded.source_version > demo_catalog.source_version
RETURNING sku, source_version;
```

This illustrates SQLite on a target table built with SQLite-compatible types/syntax; it does not mean every earlier PostgreSQL DDL statement runs unmodified on SQLite.

### 28.1. SQLite Versions

- SQLite **3.24.0+** supports UPSERT.
- SQLite **3.35.0+** supports `RETURNING`.

If your application bundles an older SQLite build, these clauses may not be available.

### 28.2. INSERT OR REPLACE Differs From UPSERT

`INSERT OR REPLACE` performs delete/replace behavior on constraint conflicts; never assume it preserves all characteristics of `ON CONFLICT DO UPDATE`.

### 28.3. Multi-Row Sources Still Need Deduplication

Do not assume `ON CONFLICT` makes duplicate keys in staging harmless. Select one latest/authoritative row per key before applying so two changes in the same batch never compete.

---

## 29. Cross-Dialect Syntax and Capability Comparison

| Requirement | PostgreSQL | SQL Server | Oracle | MySQL | SQLite |
| --- | --- | --- | --- | --- | --- |
| Upsert by unique key | `INSERT ... ON CONFLICT` | `MERGE` or UPDATE+INSERT | `MERGE` | `ON DUPLICATE KEY UPDATE` | `INSERT ... ON CONFLICT` |
| Standard set-based MERGE | Yes, since PostgreSQL 15 | Yes | Yes | Not uniform with `MERGE` on the others | No equivalent core `MERGE` |
| Preserve newer version | `DO UPDATE ... WHERE` | `WHEN MATCHED AND ...` or guarded UPDATE | `UPDATE ... WHERE` inside MERGE | Conditional expressions / transactions | `DO UPDATE ... WHERE` |
| Return modified rows | `RETURNING` | `OUTPUT INSERTED/DELETED` | DML- and release-dependent | No general DML RETURNING like PostgreSQL | `RETURNING` on supported builds |
| Count MERGE action types | Version-/mechanism-dependent | `OUTPUT $action` | Appropriate audit/result mechanisms | Typically tracked separately | Tracked separately |
| Guard duplicate keys | Unique/primary key | Unique/primary key | Unique/primary key | Unique/primary key | Unique/primary key |
| Source duplicates need pre-handling? | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** |

**Portability rule:** keep the **data contract** and **INSERT/UPDATE/IGNORE/DELETE decision rules** constant; adapt SQL syntax per DBMS. Never assume two superficially similar commands behave identically under concurrency.

## 30. Full Snapshot Sync: When Deleting Absent Rows Is Permitted

Consider deletion only when all conditions hold:

- The source is a **true full snapshot**.
- The snapshot has an explicit **scope**, e.g., `tenant_id` or `warehouse_id`.
- Every page/file/partition has been confirmed received.
- There is a consistent snapshot cutoff point.
- The target guards against an older snapshot deleting newer records.
- Backups, tombstones, audits, and recovery procedures are in place.

### 30.1. Logical Example Using Verified Staging Tables

Suppose you have:

```text
full_snapshot_items
  snapshot_id
  tenant_id
  sku
  product_name
  price
  available_qty

full_snapshot_control
  snapshot_id
  tenant_id
  is_complete
  snapshot_version
```

Only when `is_complete = TRUE` and all tenant rows are verified, consider:

```sql
-- PostgreSQL logic example; deploy only after
-- full_snapshot_items is verified complete.
DELETE FROM target_products AS t
WHERE t.tenant_id = :tenant_id
  AND EXISTS (
      SELECT 1
      FROM full_snapshot_control AS c
      WHERE c.snapshot_id = :snapshot_id
        AND c.tenant_id = t.tenant_id
        AND c.is_complete = TRUE
  )
  AND NOT EXISTS (
      SELECT 1
      FROM full_snapshot_items AS s
      WHERE s.snapshot_id = :snapshot_id
        AND s.tenant_id = t.tenant_id
        AND s.sku = t.sku
  );
```

`:tenant_id` and `:snapshot_id` are **application-layer placeholders**, not runnable parameter syntax across all SQL clients.

### 30.2. Why Is the tenant_id Filter Critical?

If a snapshot covers only tenant A while `DELETE` omits the tenant filter, it wipes out products of **all other tenants**.

Even with a tenant filter, if the snapshot missed pages and `is_complete` was marked erroneously, valid tenant A data still gets deleted.

### 30.3. Snapshot Version Must Prevent Deleting Newer State

Yesterday's snapshot might finish syncing today after newer changes already reached target. Deleting a row merely because an older snapshot omitted it is dangerous.

Design version/watermark guards restricting deletions by **snapshot cutoff**—e.g., delete/deactivate only rows **no newer than the snapshot** per contract. No single universal SQL predicate fits every source.

### 30.4. Prefer Soft Deletes / Tombstones When Replay Protection Matters

Instead of physical `DELETE`, mark:

```sql
UPDATE target_products
SET is_deleted = TRUE,
    deleted_at = CURRENT_TIMESTAMP
WHERE ...;
```

while recording the deletion version. That way replayed stale events cannot easily resurrect deleted rows.

Code snippets in this section are **design templates**; `target_products`, `full_snapshot_items`, and `full_snapshot_control` are not part of the demo dataset and must be created before execution.

---

## 31. Transactions: Data Changes and Checkpoints Must Commit Together

Suppose a worker syncs B17 and then sets `sync_batches.status = 'APPLIED'`.

A flawed implementation:

```text
1. Write catalog table
2. COMMIT catalog
3. Write batch status
4. Connection drops before status COMMIT
```

After failure, the system may not know whether B17 was applied. Thanks to idempotent upserts, re-running B17 **does not corrupt data**, yet you still need accurate checkpoints to avoid endless reprocessing.

### 31.1. Syncing Inside One Transaction

General template:

```sql
BEGIN;

-- 1. Lock/claim batch per protocol.
-- 2. Verify batch completeness and source data.
-- 3. Upsert normalized source rows.
-- 4. Write related audit/outbox/checkpoint records.

COMMIT;
```

When all relevant tables reside in **the same database** and share one transaction, target writes and checkpoints commit or roll back atomically.

### 31.2. What If Source and Target Are in Different Databases?

A local transaction at target **does not automatically make** Kafka offsets, source APIs, or source DB states atomic.

Standard solutions combine:

- **At-least-once delivery** plus idempotent writes.
- A checkpoint or event ledger table written inside the same target transaction.
- Backoff retries with error classification.
- Outbox/inbox patterns for external side effects.
- Replaying safely from a watermark without skipping events.

Never promise "end-to-end exactly-once" merely because you used `MERGE`.

## 32. Watermarks and Batch Ledgers

A control table might store:

```sql
CREATE TABLE demo_sync_batches (
    batch_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    source_min_seq BIGINT,
    source_max_seq BIGINT,
    applied_at TIMESTAMP
);
```

Yet `PRIMARY KEY(batch_id)` alone enforces only **one row per batch in the ledger**; it does not make external side effects idempotent.

### 32.1. Common Lifecycle States

```text
RECEIVED
   │
   ▼
VALIDATED
   │
   ▼
APPLYING
   │
   ▼
APPLIED
```

On error, a batch transitions to `FAILED_RETRYABLE` or `FAILED_DATA` per workflow.

These states are **application conventions**, not built-in SQL features. They must align with transactions, retry rules, and worker ownership.

### 32.2. Never Advance the Watermark Before Commit Succeeds

If a system records offset 500 as processed **before** committing changes for offsets 490–500, a crash **drops data**.

Safer order:

1. Apply events.
2. Record the checkpoint **inside the same target transaction**, when architecture permits.
3. Announce completion only after commit.

### 32.3. Batch ID Does Not Replace source_version

`batch_id` identifies a transmission, yet **does not always reflect per-SKU change order**.

If B18 arrives ahead of B17 due to network delay, not every row in B18 is newer than every row in B17. Per-key `source_version` remains essential to pick the winning state.

---

## 33. Concurrency: Two Workers Processing the Same Key

Suppose two workers concurrently receive:

```text
Worker A: A01 version 6
Worker B: A01 version 7
```

The desired final state is **version 7**, regardless of which worker arrived first.

With PostgreSQL `ON CONFLICT DO UPDATE WHERE t.source_version < EXCLUDED.source_version`, the unique index/conflict lock plus version guard coordinate both concurrent writes under the rule.

Still verify:

- Transaction isolation level.
- Locking and retries on serialization failures or deadlocks.
- Any other SQL paths updating the same row **without a version guard**.
- Multi-table writes sharing business invariants.
- Keeping checkpoints/audits aligned with committed results.

### 33.1. Unique Constraints Do Not Prevent State Regression

A primary key stops two A01 rows from existing, yet does not stop a transaction from writing:

```text
source_version = 4
price = 130
```

over version 7, **if the UPDATE lacks a version guard**. Unique constraints protect **key uniqueness**, while version guards protect **content ordering**.

### 33.2. Version-Based Optimistic Concurrency

The predicate:

```sql
WHERE incoming.source_version > target.source_version
```

works when a source supplies monotonic versions.

When updates arrive from multiple independent sources each with its own versioning, one version column is insufficient. You need ownership/conflict resolution rules such as:

- Source A owns specific columns.
- Vector clocks or per-source/per-column versions.
- Centralized logical sequence numbers.
- Domain-specific merge rules.

Never use `GREATEST(version_a, version_b)` assuming every column matches without a clear contract.

### 33.3. Retries Must Never Duplicate Side Effects

If an upsert makes zero state changes yet the app still emails "product price changed" on every B17 replay, the system is not business-idempotent.

Use an event ledger with unique keys like `(event_id)` or `(batch_id, sku, operation)`, or an outbox populated only when a write actually requires emitting an event. Bind sync writes and ledger inserts in the same transaction wherever possible.

## 34. Checksum/Hash Verification: Convenient Yet Bounded

On massive datasets, comparing every column across millions of keys is costly. Some systems compute a **hash of the normalized payload**.

Conceptual pattern:

```text
canonical_payload =
    sku | product_name | normalized_price |
    available_qty | source_version

payload_hash = SHA256(canonical_payload)
```

Then compare source and target hashes by key and version.

### 34.1. Prerequisites for Meaningful Hashes

- Identical column order.
- Identical character encoding.
- Identical normalization for `NULL` and empty strings.
- Identical decimal formatting and timezone rules.
- Identical canonicalization algorithm version.
- Unambiguous field delimiters (avoid `'ab'|'c'` colliding with `'a'|'bc'` without length prefixes or escaping).

### 34.2. Hashes Do Not Replace Diff Investigation

A hash mismatch tells you rows **may differ**, without saying **which column differs**. On mismatch, run detailed column diffs.

Matching hashes dramatically reduce mismatch odds given sound canonicalization, yet **do not offer absolute mathematical proof** due to theoretical hash collisions. Always verify covered key counts and scope too.

### 34.3. Never Use Hashes Instead of Versions for Late Updates

Hashes detect differing payloads, **not which payload is newer**.

If A01 v7 has hash X and v6 has hash Y, never pick Y merely because it differs from X. You need a version/ordering contract to determine the winner.

---

## 35. Reconciling Counts, Prices, and Total Inventory

Aggregate checks help spot anomalies fast:

```sql
SELECT
    COUNT(*) AS product_count,
    SUM(available_qty) AS total_available_qty,
    SUM(price) AS sum_catalog_prices
FROM demo_catalog;
```

On post-B17 target data:

| product_count | total_available_qty | sum_catalog_prices |
| ---: | ---: | ---: |
| 6 | 56 | 455 |

Yet aggregates **cannot verify individual records**.

### 35.1. Two Errors Can Cancel Out in Sums

For example:

- A01 is short by 5 units.
- B02 is over by 5 units.

`SUM(available_qty)` looks fine even though both SKUs are wrong. Therefore:

- Aggregates detect broad anomalies.
- Key and version comparisons verify coverage.
- Per-key payload/hash comparisons verify exact content.

### 35.2. Never Equate Sum of Catalog Prices With Revenue

`SUM(price)` on a products table is merely the sum of unit list prices across SKUs—**not revenue** or inventory valuation. Inventory valuation would be `SUM(price * available_qty)` if price semantics fit. None of these aggregates are required to equal raw delta-batch sums.

---

## 36. Reconciliation Rules for Deltas vs. Snapshots

| Check | Delta Batch | Complete Full Snapshot |
| --- | --- | --- |
| Raw rows = distinct keys? | Not necessarily; deduplicate | Verify source uniqueness within scope |
| Source key present in target after apply? | Yes, if valid upsert not superseded by tombstone/newer version | Yes, per snapshot contract |
| Target-only key is an error? | Normally **no** | Potentially extra, depending on version/scope |
| Target columns must match older source payload? | **No**, if target is newer | Define snapshot/version cutoff |
| Missing key allows DELETE? | **Never automatically** | Conditionally, after completeness verification |
| Must verify watermark? | Yes, to avoid skipped events | Yes, to avoid incomplete/stale snapshots |
| Must distinguish 0 writes from errors? | Yes | Yes |
| Must distinguish deletion from unchanged? | Explicit delete event/tombstone | Complete scoped catalog list |

## 37. Common MERGE and UPSERT Pitfalls

### 37.1. Source Has Two Rows for One Business Key

**Bug:** non-deterministic MERGE or repeated upserts on the same key.

**Fix:** source validation, version + tie-breaker deduplication, unique constraint in normalized staging.

### 37.2. Ordering Solely by Ingestion Timestamp

**Bug:** late-arriving stale events look newest.

**Fix:** authoritative source version or CDC sequence per contract.

### 37.3. Unconditional UPDATE Without Version Guard

**Bug:** replays or stale events overwrite newer state backward.

**Fix:** update only when source is strictly newer; handle equal-version payload mismatches explicitly.

### 37.4. Auto-Deleting Every Key Absent From a Batch

**Bug:** delta feed deletes all unchanged target rows.

**Fix:** delete only on verified full snapshots with exact scope and watermark checks.

### 37.5. Checking Affected Row Counts Alone

**Bug:** hides skipped records, payload conflicts, and missing keys.

**Fix:** per-key/version reconciliation plus status breakdowns.

### 37.6. Updating updated_at on Every Replay

**Bug:** business data stays unchanged while metadata/audits churn endlessly.

**Fix:** skip no-op writes or separate `last_seen_at` from `last_changed_at`.

### 37.7. Hard Delete Followed by Old Insert Replay

**Bug:** deleted record resurrects.

**Fix:** tombstones/deletion versions and retention horizons.

### 37.8. Committing Checkpoint Before Data

**Bug:** crashes skip unapplied events permanently.

**Fix:** commit target and checkpoint together, or rely on safe at-least-once replay.

### 37.9. Running Two-Sided EXCEPT Across Mismatched Scopes

**Bug:** false positives for missing/extra rows.

**Fix:** align snapshot, scope, canonicalization, and version rules.

### 37.10. Assuming MERGE Is Safer Than UPDATE/INSERT Across All DBMSs

**Bug:** overlooks versions, concurrency, engine limits, and advisories.

**Fix:** choose syntax per DBMS and workload; test plans, locks, and retries.

---

## 38. Observability and Alerting in Sync Pipelines

A sync dashboard should separate four metric groups.

### 38.1. Source Quality

- `raw_rows`: total batch rows received.
- `distinct_keys`: unique business keys.
- `duplicate_rows`: repeated rows per business key.
- `invalid_rows`: schema/contract violations.
- `conflicting_same_version_keys`: equal version, differing payloads.
- `late_or_stale_events`: events with versions below target.

### 38.2. Operation Outcomes

- `inserted_keys`.
- `updated_keys`.
- `no_op_equal_version_keys`.
- `skipped_stale_keys`.
- `deleted_or_tombstoned_keys` — when valid deletes occur.
- `transaction_committed` and transaction/batch ID.

### 38.3. Reconciliation Outcomes

- `missing_target_keys`.
- `target_stale_keys`.
- `same_version_payload_conflicts`.
- `target_newer_keys`.
- `target_only_keys`, interpreted per snapshot/delta mode.

### 38.4. Operational Health

- Batch apply duration.
- Lag behind source watermark.
- Retry counts.
- Deadlocks / serialization conflicts.
- Unique constraint errors.
- Committed watermark.
- Pending / quarantined batch counts.

### 38.5. Never Add Metrics of Different Grains

- `raw_rows` counts **staging rows**.
- `distinct_keys` counts **business keys**.
- `inserted_keys` counts **new entities**.
- `updated_keys` counts **modified entities**.
- `reconciliation_status` describes **each key's current state**.

These totals have different denominators and meanings. B17 has `8 raw rows`, `5 distinct keys`, and `3 writes`—all three numbers are simultaneously accurate.

---

## 39. Reproducible SQL Test: Apply Then Roll Back

In a learning environment, you can test an entire batch **without persisting changes** via a transaction.

### 39.1. Procedure

1. Create baseline tables and data from sections 5–6.
2. Start a transaction.
3. Snapshot pre-apply target state.
4. Run section 9's upsert.
5. Inspect `RETURNING` rows.
6. Run section 16/17 reconciliation queries.
7. Run the upsert **a second time** inside the same transaction.
8. Confirm the second run returns **0 rows** and target stays unchanged.
9. `ROLLBACK` to restore baseline data.

### 39.2. Command Frame

```sql
BEGIN;

CREATE TEMP TABLE demo_catalog_before
ON COMMIT DROP
AS SELECT * FROM demo_catalog;

-- Run the exact INSERT ... ON CONFLICT statement
-- from section 9. First run returns 3 rows.

SELECT *
FROM demo_catalog
ORDER BY sku;

-- Re-run the exact INSERT ... ON CONFLICT statement
-- from section 9. Second run returns 0 rows.

SELECT *
FROM demo_catalog
ORDER BY sku;

ROLLBACK;
```

Comments instruct the learner to **paste section 9's SQL**; this is a test harness template rather than a standalone one-click script.

### 39.3. Why Use ROLLBACK While Practicing?

`ROLLBACK` lets you test:

- Loading new batches.
- Flawed update predicates to observe bugs.
- Replay runs.
- Snapshot/transaction behavior.

without dropping and rebuilding tables every time.

**Caution:** external side effects do not roll back with the database, and sequences/identities follow their own rules. Never fire real emails or webhooks during rollback tests.

## 40. Practice Exercises and Solutions

Use the PostgreSQL dataset from sections 5–6. Unless stated otherwise, start from the **baseline target** before running B17.

### Exercise 1. Counting Rows and Distinct SKUs in B17

```sql
SELECT
    COUNT(*) AS rows_in_batch,
    COUNT(DISTINCT sku) AS unique_skus
FROM demo_source_stage
WHERE batch_id = 'B17';
```

**Answer:** `rows_in_batch = 8`, `unique_skus = 5`.

### Exercise 2. Which SKUs Have Multiple Source Rows?

```sql
SELECT sku, COUNT(*) AS n
FROM demo_source_stage
WHERE batch_id = 'B17'
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY sku;
```

**Answer:** A01 has **3**, E05 has **2**.

### Exercise 3. Picking the Right Version of E05

Source E05 has:

```text
version 1: price 99, available_qty 3
version 2: price 100, available_qty 4
```

**Answer:** pick **version 2**, price **100**, available_qty **4**. Never pick v1 simply because it arrived earlier.

### Exercise 4. Why Not Pick A01's Largest ingest_seq?

Source A01 has `ingest_seq = 8` at version **4**, while `ingest_seq = 7` has version **6**.

**Answer:** ingestion order is not business version order. Pick **version 6**.

### Exercise 5. Why Check Differing Payloads at Equal Versions?

**Answer:** if the same SKU/version has two different prices, version alone cannot resolve the truth. To avoid hiding defects, flag a conflict or apply a published resolution policy.

### Exercise 6. Predicting First-Run UPSERT Actions

**Answer:**

- A01: UPDATE.
- B02: no-op on equal version.
- C03: skip stale event.
- E05: INSERT v2.
- F06: INSERT.
- D04: keep unchanged (delta batch).

Total: **3 write actions**.

### Exercise 7. How Many RETURNING Rows on Re-Running B17?

**Answer:** **0 rows** if the first run committed cleanly with no intervening changes; target state stays unchanged.

### Exercise 8. Why Didn't C03 Update to Price 50?

Target holds C03 version **7**, while source sends version **6**.

**Answer:** `t.source_version < EXCLUDED.source_version` is false, preventing backward overwrite.

### Exercise 9. Why Wasn't D04 Deleted?

**Answer:** batch B17 sends only changed products. D04's absence **does not mean** D04 was deleted upstream.

### Exercise 10. Row Count After Upsert

Target started with 4 SKUs. Two new SKUs (E05 and F06) were added, zero deleted.

**Answer:** **6 rows**.

### Exercise 11. Total Inventory Quantity After Upsert

Post-sync `available_qty` values:

```text
A01=12, B02=20, C03=0,
D04=15, E05=4, F06=5
```

**Answer:** `12 + 20 + 0 + 15 + 4 + 5 = 56`.

### Exercise 12. Distinguishing TARGET_NEWER and TARGET_STALE

**Case A:** source version 6, target version 7.

**Case B:** source version 8, target version 7.

**Answer:**

- A is `TARGET_NEWER`: safe to skip stale source.
- B is `TARGET_STALE`: if source is valid, upsert should have raised target to v8; remaining stale post-apply signals a bug.

### Exercise 13. Two Differing Payloads at Equal Version on Replay

Target A01 is version 6, price 125. Source resends A01 version 6, price 999.

**Answer:** must not be treated as a newer update. Under the lesson's version contract, flag **SAME_VERSION_DIFFERENT_DATA** and investigate instead of silently overwriting.

### Exercise 14. Why Can COUNT(source) Differ From COUNT(target) Yet Sync Still Be Right?

**Answer:** staging holds 8 rows / 5 SKUs, while target holds 6 SKUs (including D04 absent from delta). They have different grains and scopes, so totals need not match.

### Exercise 15. What Does FULL OUTER JOIN Report for D04?

**Question:** after B17, how is D04 classified?

**Answer:** `TARGET_ONLY_EXPECTED_FOR_DELTA` — not an error needing deletion.

### Exercise 16. Can One-Way EXCEPT Prove Two Sets Are Equal?

**Answer:** No. Proving equality requires both directions (and multiplicities where needed) across matching scopes and snapshots. Delta B17 cannot be compared directly against the whole target via absolute set equality.

### Exercise 17. Is Updating updated_at on Every Replay Idempotent?

**Answer:** If `updated_at` is part of the observed state, **no**: every replay mutates that column. Refresh `updated_at` only on actual changes, or adjust the observed-state definition.

### Exercise 18. Why Can Hard Deletes Cause Resurrection?

**Answer:** once deleted, the key disappears from target; an old INSERT/UPSERT replay sees no conflict and inserts it again. Tombstones/deletion versions prevent old events from resurrecting deleted rows.

### Exercise 19. When Is NOT MATCHED BY SOURCE DELETE Allowed?

**Answer:** Only when the source is a **trusted full snapshot**, properly scoped, verified complete, and protected by version/watermark guards. Never use it on a delta feed.

### Exercise 20. Is MERGE Safe With Two Source Rows Sharing a SKU?

**Answer:** Never assume so. One target row matching two source rows can error or behave unpredictably across DBMSs. Deduplicate first.

### Exercise 21. Checkpoint Saved Before Target Write

**Scenario:** a worker marks offset 500 processed and crashes before upserting offset 500's data.

**Answer:** restarting can permanently skip that data. Bind target writes and checkpoints via transactions or safe at-least-once replay.

### Exercise 22. Two Workers Concurrently INSERT E05

**Question:** what is the hazard if the table lacks a unique constraint?

**Answer:** both insert duplicate E05 rows, violating business key uniqueness. Primary/unique constraints are mandatory alongside concurrency/retry handling.

### Exercise 23. Should batch_id Replace source_version?

**Answer:** Insufficient. Batch ID identifies a delivery batch; batch arrival order does not guarantee **per-SKU** change ordering.

### Exercise 24. How Do You Verify B17 Applied Properly?

**Answer:** verify all 5 source keys exist in target with zero `MISSING_TARGET`, `TARGET_STALE`, or `SAME_VERSION_DIFFERENT_DATA`; accept C03 `TARGET_NEWER` and D04 `TARGET_ONLY_EXPECTED_FOR_DELTA`. On the sample data, final target matches section 10's six-SKU table.

### Exercise 25. Evaluating "3 rows affected = accurate data"

**Answer:** Insufficient. Affected count reflects writes only; it never proves per-key payloads, coverage, version ordering, or correctness of keeping/deleting target-only rows. Structured reconciliation is required.

---

## 41. Test Matrix for Sync Pipelines

A serious sync system should cover at least these test cases:

| Case | Input | Expected Outcome |
| --- | --- | --- |
| New key | Absent SKU, valid version | INSERT |
| Existing newer | Source version > target | UPDATE |
| Same version, same payload | Retransmission | No-op |
| Same version, different payload | Version conflict | Alert / quarantine |
| Older version | Late event | Preserve newer target version |
| Duplicate same payload | Multiple identical source rows | Pick one, no multiplication |
| Duplicate different versions | Same SKU v1/v2 | Pick version winner |
| Duplicate same version conflicting | Two differing payloads | Reject / quarantine |
| Replayed full batch | B17 run twice | Final state unchanged |
| Concurrent workers | Same key, different versions | No duplicates, no regression |
| Partial delta | Target-only key | Keep untouched |
| Complete full snapshot | Extra key in scope | Delete / soft-delete per policy |
| Incomplete snapshot | Missing file/page | Do not delete absences |
| Delete event then stale replay | Deleted at higher version | No resurrection |
| Crash before commit | Uncommitted DML | Retry re-applies cleanly |
| Crash after commit before ack | Redelivered batch | No-op or idempotent result |
| Audit/outbox retry | Repeated event | No duplicate external event if required |
| NULLs / formatting | Nulls, decimals, timezones | Clean match after normalization |

**Every test must verify both final target state and reconciliation outputs**, not merely exit code 0.

## 42. Recommended Production Workflow

A batch sync pipeline can be structured as:

```mermaid
flowchart TD
    A["Receive batch + metadata"] --> B{"Batch complete & valid?"}
    B -->|No| X["Quarantine / retry, do not apply"]
    B -->|Yes| C["Check keys, schema, versions"]
    C --> D{"Same key/version payload conflict?"}
    D -->|Yes| X
    D -->|No| E["Dedup by version & tie-breaker"]
    E --> F["BEGIN transaction"]
    F --> G["Upsert with version guard"]
    G --> H["Reconcile source–target per policy"]
    H --> I{"Any disallowed mismatch?"}
    I -->|Yes| J["ROLLBACK & investigate / retry"]
    I -->|No| K["Write checkpoint + audit/outbox"]
    K --> L["COMMIT"]
    L --> M["Mark batch applied"]
```

In real architectures, heavy reconciliation checks may run **after commit** to avoid long transactions; in that setup, detected mismatches trigger compensation or repair jobs. The diagram illustrates **logical flow**, not a requirement to cram every check into one huge transaction.

### 42.1. Minimum Contract Before Running

Pipeline authors should document:

1. **Business key**: is SKU unique per tenant or globally?
2. **Authoritative sources**: which system owns which columns?
3. **Change ordering**: what guarantees do `source_version` or CDC offsets offer?
4. **Duplicates**: can same key+version ever carry different payloads?
5. **Feed mode**: delta, full snapshot, or mixed?
6. **Deletion policy**: explicit delete events, tombstones, or snapshot reconciliation?
7. **Update guard**: strictly greater version, or allowed equal-version updates?
8. **Scope**: which tenant, warehouse, product line, or partition?
9. **Transactions**: do target, checkpoint, and audit commit together?
10. **Replay**: what side effects occur if the same batch runs repeatedly?
11. **Reconciliation**: which statuses are valid vs. alertable?
12. **Monitoring**: how are mismatches, stale events, deadlocks, retries, and lag tracked?

### 42.2. Post-Apply Verification Checklist

For the lesson's **delta batch B17**:

1. Verify **8 source rows**, **5 business keys**.
2. Verify zero **same-version conflicting payloads**.
3. Pick the latest version per key.
4. Apply version-guarded upsert.
5. First run shows **A01 updated; E05/F06 inserted**.
6. Post-apply target has **6 SKUs**.
7. Classification yields **4 MATCH**, **1 TARGET_NEWER**, **1 TARGET_ONLY_EXPECTED_FOR_DELTA**.
8. Zero error statuses: `MISSING_TARGET`, `TARGET_STALE`, `SAME_VERSION_DIFFERENT_DATA`.
9. Replaying the same batch yields **0 additional writes** and identical table state.
10. Mark batch successful only after **commit**, with checkpoint/audit per policy.

## 43. Summary and Quick Reference Table

| Question | Rule to Remember |
| --- | --- |
| "Once I use UPSERT, is replay always safe?" | **No**; requires no-op/version guards and side-effect control |
| "What if one SKU has multiple source rows?" | Deduplicate deterministically; error on equal-version payload conflicts |
| "Is the incoming record newer or older?" | Compare versions per business key |
| "What if an older record arrives late?" | Never overwrite target backward |
| "Key absent from a delta?" | Keep target row; never auto-DELETE |
| "Key absent from a full snapshot?" | Process only after verifying completeness, scope, and version |
| "Can a deleted row be reinserted?" | Yes, unless tombstones or deletion version traces are retained |
| "Are RETURNING/OUTPUT enough to prove sync?" | No; verify final state and commit |
| "Must COUNT(source) equal COUNT(target)?" | Only when grain, scope, and definitions genuinely match |
| "Does MERGE protect concurrency automatically?" | No; unique constraints, isolation/locks, and retries remain essential |
| "Are matching hashes enough?" | Still verify keys, versions, scope, and canonicalization |
| "When should watermarks be saved?" | In sync with committed target state, avoiding skipped events |
| "How do we know sync succeeded?" | Reconcile per key against policy, distinguishing MATCH/STALE/NEWER/CONFLICT |

**Conclusion:** Synchronizing data with `UPSERT` or `MERGE` is never as simple as "UPDATE if present, INSERT if absent". Production pipelines receive replayed batches, out-of-order events, duplicate rows, mid-flight disconnects, and incomplete snapshots. Achieving **idempotent synchronization** requires unique keys, deterministic source normalization, version guards, coordinated transactions/checkpoints, and proper deletion handling. Achieving **accurate source–target reconciliation** requires comparing at the **right grain, scope, version, and source type**—cleanly distinguishing newer targets, stale sources, valid extra rows, and equal-version conflicts. When both sets of principles are designed clearly, retries cease to threaten data integrity and sync reports become explainable, verifiable, and operationally reliable.

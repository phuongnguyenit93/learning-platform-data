# The Synchronization Problem When Records May Already Exist

Data arriving from APIs, CSV files, webhooks, or ETL jobs is not always new entities. A customer may be sent multiple times, a product may have just changed price, or an older order may arrive after a newer version. If you only `INSERT`, the system may create duplicates or hit unique key errors; if you always `UPDATE`, the system may miss entities that never existed before.

The problem of the **Upsert and MERGE** chapter is **reconciling a source dataset against the current state in the target table**, and then deciding the right write action for each entity:

- **Not yet in the target:** insert the record (`INSERT`).
- **Already exists and source is newer:** update (`UPDATE`).
- **Already exists, unchanged:** keep as is, avoiding redundant updates.
- **Already exists, but source is older:** do not overwrite state backward.
- **Same identity, same version, different content:** treat as a conflict requiring investigation.
- **Exists in target, absent from source:** keep as is for **delta**, or consider deactivating/deleting if the source is a complete, latest, and authoritative **full snapshot**.

This lesson uses PostgreSQL 15+ to practice both `INSERT ... ON CONFLICT` and `MERGE`, while explaining rules applicable across many SQL database management systems.

## 1. Synchronization Is Not Just an INSERT Statement

Suppose the customers table currently has:

```text
CRM / C-001 → An, 10 points, revision 1
CRM / C-002 → Binh, 20 points, revision 3
CRM / C-003 → Chi, 5 points, revision 1
```

Newly received data:

```text
CRM / C-001 → An Nguyen, 12 points, revision 2
CRM / C-002 → Binh, 20 points, revision 3
CRM / C-004 → Em, 0 points, revision 1
CRM / C-005 → Hoa, 8 points, revision 1
```

If you only run `INSERT` for all four rows, C-001 and C-002 will conflict with existing customers. If you only run `UPDATE`, C-004 and C-005 will not be created. If you delete every target row not in the four source rows, C-003 is lost even though the source may only be sending one batch's changes.

**Right or wrong depends on the source contract**, not just on SQL syntax.

### 1.1. Decision Flowchart

```mermaid
flowchart TD
    S["A valid source row"] --> M{"Same key already in target?"}
    M -- No --> I["INSERT"]
    M -- Yes --> R{"Newer revision?"}
    R -- Yes --> U["UPDATE"]
    R -- No --> Q{"Equal revision?"}
    Q -- No --> O["Skip stale record"]
    Q -- Yes --> D{"Identical payload?"}
    D -- Yes --> N["Unchanged"]
    D -- No --> E["Conflict: alert or quarantine"]
```

Rows **only in the target** are evaluated by a separate decision during full snapshot synchronization and do not automatically fall into the branches above.

### 1.2. Terminology

| Term | Explanation |
| --- | --- |
| Source | Newly received dataset, typically from staging |
| Target | Destination table to synchronize |
| Matched | Source and target share the same identifying key |
| Not matched | No corresponding row exists in the specified comparison direction |
| Upsert | Insert if not present, update if already present according to policy |
| MERGE | Declarative SQL statement defining action branches between source and target |
| Business key | Key identifying the same business entity |
| Grain | What entity or event a single row represents |
| Delta | Only the records that changed |
| Full snapshot | All records within a defined scope at a point in time |
| Revision | Source version used to determine which update is newer |
| Idempotency | Re-running the same data causes no unintended state changes |

## 2. Business Key and Scope Must Be Defined First

Suppose a company has multiple tenants and two systems, CRM and POS. Both systems can issue the code `C-001`. The rows:

```text
Tenant 1 / CRM / C-001
Tenant 1 / POS / C-001
Tenant 2 / CRM / C-001
```

can be **three different entities**. In this example, the business key is:

```text
(tenant_id, source_system, external_customer_id)
```

Every record-matching join, unique constraint, and update condition must use **that complete key set**.

### 2.1. A Surrogate Key Is Not a Business Key

An auto-generated `customer_pk` helps child tables reference a row in the target, but does not by itself prevent the same customer from being loaded as two rows with two different surrogate keys.

A safe design has both:

```sql
customer_pk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
UNIQUE (tenant_id, source_system, external_customer_id)
```

- `PRIMARY KEY` identifies the technical row.
- `UNIQUE` on the business key prevents two rows from representing the same customer under the source contract.

Emails, person names, or phone numbers can change or collide, so they are rarely suitable stable keys for customer upserts. Without a stable key, you must solve **entity resolution**, rather than expecting `MERGE` to guess whether two people are the same person.

### 2.2. Do Not Add Load Date to the Key to Avoid Conflicts

If the key is `(tenant_id, external_customer_id, load_date)`, the same customer loaded on 06/01 and 06/02 becomes **two different keys**. `load_date` is usually batch metadata, not part of a customer's identity.

## 3. Delta vs. Full Snapshot: The Difference That Governs Deletion

A **delta** only describes source records that changed. Not seeing C-003 in a delta does not mean C-003 was deleted. With a delta, typically:

- New key → insert.
- Existing key, newer revision → update.
- Existing key, equal/older revision → do not update or check for conflict.
- Missing key → keep as is.
- Delete only when there is an explicit delete event.

A **full snapshot** is a complete capture within a **specific scope**, such as "all active CRM customers of tenant 1 at snapshot 10". If the source guarantees the snapshot is complete and the latest, the absence of C-003 can mean C-003 **is no longer in the active set**.

| Situation | Delta | Valid Full Snapshot |
| --- | --- | --- |
| Source has a new key | INSERT | INSERT |
| Source has a newer record | UPDATE | UPDATE |
| Source has an unchanged record | Keep as is | Keep as is |
| Target has a row absent from source | **Keep as is** | Can deactivate/delete within scope |
| Source missed pages or was truncated | Must not infer deletion | **Do not** process absences |
| Older snapshot arrives after newer snapshot | Do not apply as newer | Must block applying the older snapshot |

**Never write `DELETE`/`UPDATE inactive` based on "absent from source" before proving the source is a full snapshot with the right scope and ordering.**

## 4. Creating Re-runnable PostgreSQL Data

All tables below are **TEMP TABLEs** for practicing in a single session; the data is fixed so you can verify it by hand.

### 4.1. Target Table with Unique Key

```sql
CREATE TEMP TABLE demo_customer_target_285 (
    customer_pk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    source_system TEXT NOT NULL,
    external_customer_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    loyalty_points INTEGER NOT NULL CHECK (loyalty_points >= 0),
    source_revision INTEGER NOT NULL CHECK (source_revision >= 1),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_demo_customer_business_285
        UNIQUE (tenant_id, source_system, external_customer_id),
    CONSTRAINT ck_demo_customer_key_nonempty_285
        CHECK (
            BTRIM(source_system) <> ''
            AND BTRIM(external_customer_id) <> ''
        )
);
```

The unique constraint prevents multiple writers from writing two rows with the same key tuple, even when earlier `SELECT` queries concurrently saw the key did not exist yet.

### 4.2. Five Initial Customers

```sql
INSERT INTO demo_customer_target_285 (
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision, is_active
)
VALUES
    (1, 'CRM', 'C-001', 'An',    'an@example.test',    10, 1, TRUE),
    (1, 'CRM', 'C-002', 'Binh',  'binh@example.test',  20, 3, TRUE),
    (1, 'CRM', 'C-003', 'Chi',   'chi@example.test',    5, 1, TRUE),
    (2, 'CRM', 'C-001', 'Dung',  'dung@example.test',   7, 1, TRUE),
    (1, 'POS', 'C-001', 'Giang', 'giang@example.test', 30, 1, TRUE);
```

| Tenant | Source | Customer ID | Points | Revision | Active |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | CRM | C-001 | 10 | 1 | TRUE |
| 1 | CRM | C-002 | 20 | 3 | TRUE |
| 1 | CRM | C-003 | 5 | 1 | TRUE |
| 1 | POS | C-001 | 30 | 1 | TRUE |
| 2 | CRM | C-001 | 7 | 1 | TRUE |

The sync batch in this lesson **belongs only to tenant 1 / CRM**. The two rows outside that scope must remain untouched.

### 4.3. Staging Table Preserving Raw Source Copies

```sql
CREATE TEMP TABLE demo_customer_stage_285 (
    batch_id INTEGER NOT NULL,
    source_row_no INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    source_system TEXT NOT NULL,
    external_customer_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    loyalty_points INTEGER NOT NULL CHECK (loyalty_points >= 0),
    source_revision INTEGER NOT NULL CHECK (source_revision >= 1),
    PRIMARY KEY (batch_id, source_row_no)
);
```

`(batch_id, source_row_no)` identifies **an ingested row**, not a customer. We omit the business unique constraint in staging so we can detect duplicates and multiple versions within the same batch.

### 4.4. Batch 10

```sql
INSERT INTO demo_customer_stage_285 (
    batch_id, source_row_no, tenant_id, source_system,
    external_customer_id, full_name, email,
    loyalty_points, source_revision
)
VALUES
    (10, 1, 1, 'CRM', 'C-001', 'An Nguyen',
        'an.new@example.test', 12, 2),
    (10, 2, 1, 'CRM', 'C-002', 'Binh',
        'binh@example.test', 20, 3),
    (10, 3, 1, 'CRM', 'C-004', 'Em',
        'em@example.test', 0, 1),
    (10, 4, 1, 'CRM', 'C-004', 'Em',
        'em@example.test', 0, 1),
    (10, 5, 1, 'CRM', 'C-005', 'Hoa',
        'hoa@example.test', 8, 1),
    (10, 6, 1, 'CRM', 'C-002', 'Binh',
        'binh@example.test', 15, 2);
```

Batch 10 has **6 source rows**, but only **4 business keys**:

| Key | Source rows | Meaning |
| --- | --- | --- |
| C-001 | Row 1, rev 2 | New update |
| C-002 | Row 2 rev 3, row 6 rev 2 | Two versions; pick rev 3 |
| C-004 | Rows 3 and 4 both rev 1 | Exact duplicate |
| C-005 | Row 5 rev 1 | New key |

## 5. Checking Staging Before Syncing

### 5.1. Detecting Duplicate Keys Within a Batch

```sql
SELECT
    tenant_id,
    source_system,
    external_customer_id,
    COUNT(*) AS source_rows,
    MIN(source_revision) AS oldest_revision,
    MAX(source_revision) AS newest_revision
FROM demo_customer_stage_285
WHERE batch_id = 10
GROUP BY tenant_id, source_system, external_customer_id
HAVING COUNT(*) > 1
ORDER BY external_customer_id;
```

The result contains **C-002 and C-004**. Same-revision duplicates and different versions are two situations that must be distinguished.

### 5.2. Same Key and Revision with Different Payload Is a Conflict

A source guarantees that each version of each customer has one deterministic state. If two rows have the same key/revision but differ in name, email, or points, you should not arbitrarily pick the last row:

```sql
SELECT
    a.external_customer_id,
    a.source_revision,
    a.source_row_no AS row_a,
    b.source_row_no AS row_b
FROM demo_customer_stage_285 AS a
JOIN demo_customer_stage_285 AS b
    ON a.batch_id = b.batch_id
   AND a.tenant_id = b.tenant_id
   AND a.source_system = b.source_system
   AND a.external_customer_id = b.external_customer_id
   AND a.source_revision = b.source_revision
   AND a.source_row_no < b.source_row_no
WHERE a.batch_id = 10
  AND ROW(a.full_name, a.email, a.loyalty_points)
      IS DISTINCT FROM
      ROW(b.full_name, b.email, b.loyalty_points);
```

In the sample data, the result is **empty**; the two C-004 rows are identical. `IS DISTINCT FROM` is helpful because it compares deterministically even when one or both sides contain `NULL`.

If rows are returned, you must quarantine, raise an error, or apply a precedence rule confirmed by the source. Never use `ROW_NUMBER` to silently mask conflicting data.

### 5.3. Selecting One Row per Key

```sql
CREATE TEMP TABLE demo_customer_ready_285 AS
WITH ranked AS (
    SELECT
        s.tenant_id,
        s.source_system,
        s.external_customer_id,
        s.full_name,
        s.email,
        s.loyalty_points,
        s.source_revision,
        ROW_NUMBER() OVER (
            PARTITION BY
                s.tenant_id,
                s.source_system,
                s.external_customer_id
            ORDER BY
                s.source_revision DESC,
                s.source_row_no DESC
        ) AS rn
    FROM demo_customer_stage_285 AS s
    WHERE s.batch_id = 10
      AND s.tenant_id = 1
      AND s.source_system = 'CRM'
)
SELECT
    tenant_id,
    source_system,
    external_customer_id,
    full_name,
    email,
    loyalty_points,
    source_revision
FROM ranked
WHERE rn = 1;

CREATE UNIQUE INDEX uq_demo_customer_ready_285
ON demo_customer_ready_285 (
    tenant_id, source_system, external_customer_id
);
```

`ROW_NUMBER` picks the highest revision. `source_row_no DESC` only provides deterministic tie-breaking within the batch; it **does not prove** the later row is more accurate when revisions are equal. The conflict check in the previous section is still necessary.

`ready` has four rows:

| Customer ID | Name | Points | Revision |
| --- | --- | ---: | ---: |
| C-001 | An Nguyen | 12 | 2 |
| C-002 | Binh | 20 | 3 |
| C-004 | Em | 0 | 1 |
| C-005 | Hoa | 8 | 1 |

The unique index on `ready` ensures you never feed two source rows with the same key into the same multi-row upsert/merge statement.

## 6. Classifying INSERT, UPDATE, UNCHANGED, and STALE

Before writing, use `LEFT JOIN` to **preview** the intended actions:

```sql
SELECT
    s.external_customer_id,
    s.source_revision AS incoming_revision,
    t.source_revision AS stored_revision,
    CASE
        WHEN t.customer_pk IS NULL THEN 'INSERT'
        WHEN s.source_revision > t.source_revision THEN 'UPDATE'
        WHEN s.source_revision < t.source_revision THEN 'STALE'
        WHEN ROW(s.full_name, s.email, s.loyalty_points)
             IS DISTINCT FROM
             ROW(t.full_name, t.email, t.loyalty_points)
            THEN 'CONFLICT_SAME_REVISION'
        ELSE 'UNCHANGED'
    END AS proposed_action
FROM demo_customer_ready_285 AS s
LEFT JOIN demo_customer_target_285 AS t
    ON t.tenant_id = s.tenant_id
   AND t.source_system = s.source_system
   AND t.external_customer_id = s.external_customer_id
ORDER BY s.external_customer_id;
```

From the initial state:

| Customer ID | Source Revision | Target Revision | Classification |
| --- | ---: | ---: | --- |
| C-001 | 2 | 1 | UPDATE |
| C-002 | 3 | 3 | UNCHANGED |
| C-004 | 1 | `NULL` | INSERT |
| C-005 | 1 | `NULL` | INSERT |

Use `t.customer_pk IS NULL` to check for non-matching rows because the target primary key is never `NULL` on real rows.

**This classification table is only a point-in-time read snapshot.** It does not guarantee the state will not change before another worker writes. When executing, you must rely on unique constraints, transactions, and atomic conflict handling.

## 7. Approach A: INSERT ... ON CONFLICT DO UPDATE

PostgreSQL supports upserts on a unique key via `ON CONFLICT`. This is a concise approach when you need "insert if absent, update if present with a newer version".

```sql
INSERT INTO demo_customer_target_285 AS t (
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision
)
SELECT
    s.tenant_id, s.source_system, s.external_customer_id,
    s.full_name, s.email, s.loyalty_points, s.source_revision
FROM demo_customer_ready_285 AS s
WHERE TRUE
ON CONFLICT (
    tenant_id, source_system, external_customer_id
)
DO UPDATE SET
    full_name = EXCLUDED.full_name,
    email = EXCLUDED.email,
    loyalty_points = EXCLUDED.loyalty_points,
    source_revision = EXCLUDED.source_revision,
    is_active = TRUE,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_revision > t.source_revision
RETURNING
    tenant_id, source_system, external_customer_id,
    full_name, loyalty_points, source_revision;
```

Here:

- `ON CONFLICT (...)` specifies the constraint/columns used to detect duplicate keys.
- `EXCLUDED` is the row **proposed for insertion**.
- `t` is the row already existing in the target table.
- `WHERE EXCLUDED.source_revision > t.source_revision` updates only when the source record is newer.
- `RETURNING` in PostgreSQL returns rows **actually inserted or updated**, not matched rows whose update was skipped.
- `WHERE TRUE` in `INSERT ... SELECT` avoids syntactic ambiguity between a join's `ON` clause and `ON CONFLICT`; it does not filter rows.

**First-run result:** C-001 is updated; C-004 and C-005 are inserted; C-002 is unchanged. `RETURNING` returns **3 rows** and the target table has **7 rows**.

### 7.1. Re-running the Same Source

When re-running the exact same UPSERT:

- C-001 is already at revision 2.
- C-002 is already at revision 3.
- C-004 and C-005 are already at revision 1.

No revision is greater, so the UPDATE branch is not executed and `RETURNING` yields **0 rows**. That is **idempotent behavior with respect to customer state** under this lesson's revision policy.

However, an attempted insert may still consume identity/sequence values or leave traces in certain technical components. Do not use continuity of auto-increment IDs as a correctness metric for upserts.

### 7.2. DO NOTHING vs. DO UPDATE

If you only need to write when the key has never appeared:

```sql
INSERT INTO demo_customer_target_285 (
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision
)
SELECT
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision
FROM demo_customer_ready_285
WHERE TRUE
ON CONFLICT (
    tenant_id, source_system, external_customer_id
)
DO NOTHING;
```

`DO NOTHING` **preserves** the target row even when the source has a newer revision. It fits immutable/first-write-wins data, but is unsuitable when valid updates like C-001 must be applied.

### 7.3. Why Is a Real UNIQUE Constraint Needed?

An `INSERT ... SELECT ... WHERE NOT EXISTS` statement is not safe enough if it relies solely on the check. Two sessions simultaneously seeing that C-004 does not exist and both inserting will cause a race condition.

`UNIQUE` protects identity at the database layer; `ON CONFLICT` tells PostgreSQL how to behave upon encountering that conflict. The two components solve two different roles.

## 8. Approach B: MERGE with MATCHED and NOT MATCHED Branches

PostgreSQL 15+ supports `MERGE`. The example below is an **alternative** to the UPSERT in section 7. If you want to compare the first-run result, restore the initial target state from section 4 instead of running both approaches back-to-back on the already-updated table.

```sql
MERGE INTO demo_customer_target_285 AS t
USING demo_customer_ready_285 AS s
ON (
    t.tenant_id = s.tenant_id
    AND t.source_system = s.source_system
    AND t.external_customer_id = s.external_customer_id
)
WHEN MATCHED
     AND s.source_revision > t.source_revision
THEN UPDATE SET
    full_name = s.full_name,
    email = s.email,
    loyalty_points = s.loyalty_points,
    source_revision = s.source_revision,
    is_active = TRUE,
    updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED
THEN INSERT (
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision
)
VALUES (
    s.tenant_id, s.source_system, s.external_customer_id,
    s.full_name, s.email, s.loyalty_points, s.source_revision
);
```

Reading the semantics:

1. `USING` specifies the prepared source set.
2. `ON` answers whether two rows are **the same entity**.
3. `WHEN MATCHED AND ...` updates only when the source revision exceeds the target revision.
4. `WHEN NOT MATCHED` creates customers that do not exist yet.
5. A row that is matched but does not satisfy the update condition may remain unchanged.

The business outcome from the initial state is the same: update C-001, insert C-004/C-005, keep C-002.

### 8.1. ON Should Only Express the Identifying Key

A common mistake:

```sql
-- AVOID: putting version conditions in ON.
ON (
    t.tenant_id = s.tenant_id
    AND t.source_system = s.source_system
    AND t.external_customer_id = s.external_customer_id
    AND s.source_revision > t.source_revision
)
```

If the source has an equal or older revision than the target, the `ON` predicate may fail to match, causing the source row to be treated as **NOT MATCHED**, and then the `INSERT` branch tries to create an already-existing key.

**ON must answer "same entity?", while the WHEN MATCHED condition must answer "should that entity be updated?"** Do not arbitrarily put `t.is_active` or status conditions in `ON` if an inactive entity is still the same customer by key.

### 8.2. MERGE Does Not Automatically Handle Target-Only Rows

The `MERGE` above handles source rows that are matched or not yet in target. It does **nothing** to C-003, which exists only in the target.

Some DBMSs/versions support a branch for rows with no corresponding source row; syntax varies. In the PostgreSQL example, we use a separate `UPDATE ... NOT EXISTS` step and strictly scope it to the snapshot.

### 8.3. MERGE Does Not Deduplicate the Source

If `USING` contains multiple rows with the same key and both attempt to affect a single target row, the engine may reject modifying the same row multiple times. Therefore, `demo_customer_ready_285` must be built with **one row per business key** before MERGE.

`MERGE` should also not be assumed to have the exact same contention semantics as PostgreSQL's `ON CONFLICT`; concurrent writes still require unique constraints, error handling, and appropriate retries.

## 9. Target-Only Rows: Scoped Soft-Delete

Suppose batch 10 is confirmed to be the **latest and complete full snapshot** of **tenant 1 / CRM**. C-003 is absent from the prepared source. The lesson's rule is to **deactivate** it, not physically delete it:

```sql
UPDATE demo_customer_target_285 AS t
SET
    is_active = FALSE,
    updated_at = CURRENT_TIMESTAMP
WHERE t.tenant_id = 1
  AND t.source_system = 'CRM'
  AND t.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM demo_customer_ready_285 AS s
      WHERE s.tenant_id = t.tenant_id
        AND s.source_system = t.source_system
        AND s.external_customer_id = t.external_customer_id
  );
```

This step updates **only C-003** in the sample state.

The filters `t.tenant_id = 1` and `t.source_system = 'CRM'` must be applied to the **target table**. If omitted, customers outside the snapshot scope (tenant 2 or POS) could also be marked absent.

### 9.1. Do Not Run on Deltas or Incomplete Snapshots

With a delta source, an absent key may simply be **completely unchanged**. With a snapshot missing a page, an absent row may still exist in the source.

Therefore, only apply this step when:

- The source confirms the **full scope**.
- All pages/files have arrived and passed integrity checks.
- The snapshot has the latest sequence according to source rules.
- The tenant/source scope is exact.
- Business policy allows deactivation due to absence.

An empty snapshot only means "no customers" when the source explicitly confirms that. It can also be the result of a failed file load.

### 9.2. Inactive vs. Physical DELETE

`is_active=FALSE` preserves keys, data relationships, and history. `DELETE` can break links, hit foreign key errors, or lose audit-critical information.

"Absent from snapshot" should not necessarily be equated with "deleted". You can add an `inactive_reason` or `last_seen_snapshot_seq` field to represent the exact meaning.

## 10. Wrapping Operations in a Transaction

A snapshot sync run may require all of:

1. Verifying the latest snapshot and valid source.
2. Upserting customers present in the source.
3. Deactivating absent customers in a full snapshot.
4. Recording the watermark and reconciliation metrics.

If the upsert succeeds but absence handling fails, the system can be left in a half-synced state. Use a transaction to keep the steps that must stay consistent together:

```sql
BEGIN;

-- Verify authorization to apply and the snapshot watermark.
-- UPSERT or MERGE customers from the ready set.
-- Only for a valid full snapshot: deactivate absent customers.
-- Record snapshot completion and reconciliation metrics.

COMMIT;
```

If a step fails:

```sql
ROLLBACK;
```

In production systems, loading large datasets into staging can finish **before the short transaction that applies changes**. Never keep a transaction open while waiting for file downloads over the network.

### 10.1. Runnable Sample Transaction with ON CONFLICT

If you want to execute both main actions on the sample dataset in one transaction, starting from the initial state, use:

```sql
BEGIN;

INSERT INTO demo_customer_target_285 AS t (
    tenant_id, source_system, external_customer_id,
    full_name, email, loyalty_points, source_revision
)
SELECT
    s.tenant_id, s.source_system, s.external_customer_id,
    s.full_name, s.email, s.loyalty_points, s.source_revision
FROM demo_customer_ready_285 AS s
WHERE TRUE
ON CONFLICT (
    tenant_id, source_system, external_customer_id
)
DO UPDATE SET
    full_name = EXCLUDED.full_name,
    email = EXCLUDED.email,
    loyalty_points = EXCLUDED.loyalty_points,
    source_revision = EXCLUDED.source_revision,
    is_active = TRUE,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_revision > t.source_revision;

-- Valid only if the batch is a complete, latest full snapshot.
UPDATE demo_customer_target_285 AS t
SET
    is_active = FALSE,
    updated_at = CURRENT_TIMESTAMP
WHERE t.tenant_id = 1
  AND t.source_system = 'CRM'
  AND t.is_active = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM demo_customer_ready_285 AS s
      WHERE s.tenant_id = t.tenant_id
        AND s.source_system = t.source_system
        AND s.external_customer_id = t.external_customer_id
  );

COMMIT;
```

This is a **practice transaction** assuming the snapshot has already been validated and no other worker is running concurrently on the same scope. Subsequent sections add stale-snapshot protection and concurrent writes for production workflows.

### 10.2. Expected Final State

```sql
SELECT
    tenant_id, source_system, external_customer_id,
    full_name, loyalty_points, source_revision, is_active
FROM demo_customer_target_285
ORDER BY tenant_id, source_system, external_customer_id;
```

| Tenant | Source | Customer | Name | Points | Revision | Active |
| ---: | --- | --- | --- | ---: | ---: | --- |
| 1 | CRM | C-001 | An Nguyen | 12 | 2 | TRUE |
| 1 | CRM | C-002 | Binh | 20 | 3 | TRUE |
| 1 | CRM | C-003 | Chi | 5 | 1 | FALSE |
| 1 | CRM | C-004 | Em | 0 | 1 | TRUE |
| 1 | CRM | C-005 | Hoa | 8 | 1 | TRUE |
| 1 | POS | C-001 | Giang | 30 | 1 | TRUE |
| 2 | CRM | C-001 | Dung | 7 | 1 | TRUE |

After syncing, there are **7 rows**, consisting of **6 active** and **1 inactive**. C-003 remains to preserve identity and history. The two out-of-scope customers are unchanged.

If you ran the upsert in section 7 and then ran the sample transaction, the target table still converges to this state; however, to observe exactly **3 changes on the first run**, choose only one execution path from the initial state.

## 11. Why Must Snapshot Ordering Be Protected at the Batch Level?

The `source_revision` condition in `ON CONFLICT` protects **an individual customer** from stale updates. However, a full snapshot also involves comparing **the set of customers**, so you need to know which snapshot is newest.

Suppose:

```text
Snapshot 11 (new): C-001, C-002, C-004, C-005, C-006
Snapshot 10 (old): C-001, C-002, C-004, C-005
```

If snapshot 11 has already been applied and another worker runs the `NOT EXISTS` step of snapshot 10, customer C-006 can be marked inactive even though the latest version confirmed the customer exists.

That is a **set-level state regression** bug, which cannot be solved solely by comparing `source_revision` of rows **present** in the source.

### 11.1. Watermark by Tenant and Source

A common design uses a table tracking the applied snapshot sequence:

```sql
CREATE TEMP TABLE demo_sync_cursor_285 (
    tenant_id INTEGER NOT NULL,
    source_system TEXT NOT NULL,
    applied_snapshot_seq BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, source_system)
);
```

The source must provide a `snapshot_seq` that **monotonically increases in the exact order snapshots were generated**, not merely a batch number assigned when the pipeline received a file.

A step to claim the right to apply snapshot 10:

```sql
INSERT INTO demo_sync_cursor_285 AS c (
    tenant_id,
    source_system,
    applied_snapshot_seq
)
VALUES (1, 'CRM', 10)
ON CONFLICT (tenant_id, source_system)
DO UPDATE SET
    applied_snapshot_seq = EXCLUDED.applied_snapshot_seq
WHERE
    EXCLUDED.applied_snapshot_seq > c.applied_snapshot_seq
RETURNING
    tenant_id,
    source_system,
    applied_snapshot_seq;
```

Meaning:

- If tenant 1 / CRM has never been synced, create watermark 10.
- If currently at snapshot 9, advance to 10.
- If already at snapshot 10 or 11, do not accept snapshot 10 again; `RETURNING` returns **0 rows**.

**Important:** this step and all target data changes must reside **in the same transaction**. Only execute the UPSERT and deactivation step when the watermark has been accepted. If any operation fails, roll back both the watermark and data changes.

Do not use the standalone snippet above as a "completion marker" before syncing. In a real workflow, the application or stored procedure must branch on `RETURNING` and commit/rollback atomically; locking and retries must also be designed if multiple workers process the same scope.

### 11.2. Empty Snapshots Must Be Verified

If `ready` is empty, `UPDATE ... NOT EXISTS` will deactivate **every active customer in scope**. This is only valid if the source proves the snapshot is complete and genuinely has zero customers left.

Before applying, check:

1. Manifest/total pages and file counts are complete.
2. Checksums or completion markers if available.
3. Tenant/source scope is accurate.
4. No missing-key records or unexpectedly skipped errors occurred.
5. Newer snapshot ordering has been verified.
6. Deletion/deactivation rules are approved.

**Never treat "staging query returned 0 rows" as proof that "the source has 0 entities".**

## 12. Late-Arriving Stale Records and Equal-Revision Payload Mismatches

There are two distinct anomaly patterns.

### 12.1. Stale Record Arriving After a Newer Record

Target currently holds:

```text
C-001: loyalty_points=12, revision=2
```

A late-arriving message contains:

```text
C-001: loyalty_points=10, revision=1
```

`ON CONFLICT ... WHERE EXCLUDED.source_revision > t.source_revision` does not update, so the target is not overwritten backward to 10. This is a critical property of synchronization from at-least-once event sources.

### 12.2. Equal Revision with Different Information

Target has C-001 revision 2, 12 points; a source record also has revision 2, but 99 points. If the policy only updates when revision is strictly greater, the statement will **skip**, yet that is not enough to consider the data valid.

Finding conflicting equal-revision rows:

```sql
SELECT
    s.external_customer_id,
    s.source_revision,
    s.loyalty_points AS incoming_points,
    t.loyalty_points AS stored_points
FROM demo_customer_ready_285 AS s
JOIN demo_customer_target_285 AS t
    ON t.tenant_id = s.tenant_id
   AND t.source_system = s.source_system
   AND t.external_customer_id = s.external_customer_id
WHERE s.source_revision = t.source_revision
  AND ROW(s.full_name, s.email, s.loyalty_points)
      IS DISTINCT FROM
      ROW(t.full_name, t.email, t.loyalty_points)
ORDER BY s.external_customer_id;
```

In a properly synced sample dataset, the result is empty. If rows appear, you may need to:

- Log the event to an error/quarantine table.
- Reconcile with the origin system.
- Mark the batch as incomplete.
- Avoid arbitrarily treating the "later-arriving record" as authoritative unless specified by the source.

### 12.3. Using Source Timestamps When No Revision Exists?

`source_changed_at` is sometimes used to determine newer vs. older. However, timestamps can collide, source clocks can drift, or data can arrive out of order. If you choose:

```sql
WHERE EXCLUDED.source_changed_at > t.source_changed_at
```

there must be a contract that the timestamp reflects **reliable per-entity change ordering**. Do not arbitrarily use the target system's `received_at` or `updated_at` as a source version.

## 13. Reactivation: Customer Absent and Then Reappearing

After snapshot 10, C-003 was marked inactive. Suppose complete snapshot 11 contains C-003 again with **the same revision 1**. The upsert condition:

```sql
WHERE EXCLUDED.source_revision > t.source_revision
```

does not trigger because the revisions are equal, so it **does not automatically re-enable `is_active`**.

Reason: **presence in a snapshot** and **customer attribute revision** are two different kinds of information. A customer can leave the active set and return without changing name, email, or points.

If the business contract lets the latest snapshot govern active membership, you can add a step reactivating keys present in an **accepted snapshot** with an equal revision:

```sql
-- Run only with a latest, complete, and accepted snapshot.
UPDATE demo_customer_target_285 AS t
SET
    is_active = TRUE,
    updated_at = CURRENT_TIMESTAMP
FROM demo_customer_ready_285 AS s
WHERE t.tenant_id = s.tenant_id
  AND t.source_system = s.source_system
  AND t.external_customer_id = s.external_customer_id
  AND t.is_active = FALSE
  AND s.source_revision = t.source_revision;
```

In the current snapshot 10, C-003 is not in `ready`, so this step does not alter it. The example merely illustrates the mechanism for a newer snapshot **that includes the key again**.

If the source has a lower revision but a newer snapshot, verify source consistency; do not automatically restore or overwrite business fields when two ordering signals conflict.

**Takeaway:** full snapshots need `last_seen_snapshot_seq`, membership state, or a dedicated reactivation policy; do not overload a single payload revision column with every kind of change.

## 14. NULL in Sync Data: Clear Value or Field Not Sent?

Suppose the `email` column is currently `'an@example.test'`, while the new source record has `email = NULL`.

There are two interpretations:

1. **Full replacement:** the source confirms the customer no longer has an email. `NULL` means **clear the existing email value**.
2. **Partial patch:** the source did not send the email field while updating another field. `NULL` in staging may just signal **the field was omitted from the payload**.

These two semantics differ and cannot share the same UPDATE statement without defining the contract.

### 14.1. Full Replacement

In the main upsert example, we wrote:

```sql
email = EXCLUDED.email
```

If the source has `email = NULL`, the target email becomes `NULL`. This is correct if every source record is a **complete state** authorized to replace the existing record.

### 14.2. Partial Patch

For patches, store an additional flag indicating **whether the field was sent**, such as `email_present`, rather than overloading `NULL` for both "omitted" and "clear":

```sql
-- Conceptual pattern for a stage table with an email_present column:
UPDATE some_customer_target AS t
SET email =
    CASE
        WHEN s.email_present THEN s.email
        ELSE t.email
    END
FROM some_customer_patch_stage AS s
WHERE t.business_key = s.business_key;
```

This is a **conceptual pattern**; the two tables here are not part of the hands-on dataset. When `email_present=TRUE` and `s.email=NULL`, we **explicitly clear the email**. When `email_present=FALSE`, we preserve the old email.

### 14.3. Why Can COALESCE Be Wrong?

```sql
email = COALESCE(EXCLUDED.email, t.email)
```

will **never allow clearing an email to NULL** once the target holds a value. This approach is only valid when the business guarantees `NULL` always means "do not update", and never means "remove information".

To compare nullable payloads, use `IS DISTINCT FROM` instead of `=` or `<>` when you need a deterministic true/false result.

## 15. UNIQUE, NULL, and Key Normalization

### 15.1. UNIQUE with NULL Does Not Always Prevent Duplicates

In PostgreSQL, a standard unique constraint treats `NULL` values as distinct when checking uniqueness, so multiple rows can share `NULL` in a key component.

```sql
CREATE TEMP TABLE demo_nullable_key_285 (
    tenant_id INTEGER NOT NULL,
    external_id TEXT,
    UNIQUE (tenant_id, external_id)
);

INSERT INTO demo_nullable_key_285 VALUES
    (1, NULL),
    (1, NULL);
```

Both rows can be accepted under PostgreSQL's default unique behavior. If `external_id` is a **mandatory** identifying component, declare it `NOT NULL` from the start. PostgreSQL 15+ provides `UNIQUE NULLS NOT DISTINCT` for a policy that treats `NULL`s as not distinct, though that does not always fit business semantics; multiple distinct entities may simultaneously lack an ID.

### 15.2. Case, Whitespace, and Collation Rules

`'C-001'` and `' c-001 '` may be the same code if the source confirms whitespace trimming and case-insensitivity, or they may be distinct if codes are exact byte-sensitive strings.

Do not arbitrarily use:

```sql
UPPER(TRIM(external_customer_id))
```

without verifying the contract. Wrong normalization can merge two real customers into one. When normalization is required, store both the **raw key** for auditing and the **canonical key** for uniqueness, consistently across staging, joins, and conflict targets.

### 15.3. Soft-Delete and Unique Keys

If a table keeps inactive rows with the same business key, a table-wide unique constraint prevents inserting "a new record with the same key". This is usually desirable if the inactive record still represents **the same entity** and should be reactivated.

Another rule is "unique only among active rows", which can use a partial unique index in PostgreSQL:

```sql
-- Conceptual DDL example for another table:
CREATE UNIQUE INDEX uq_active_customer
ON some_customers (tenant_id, external_id)
WHERE deleted_at IS NULL;
```

However, that permits multiple historical rows with the same key; during synchronization, you need a clear policy on **restoring an old row vs. creating a new entity**, not merely adding a predicate to the index.

## 16. Avoiding Unsafe Concurrent Writes: Pre-Checking Is Not Enough

An intuitive approach:

```sql
SELECT 1
FROM demo_customer_target_285
WHERE tenant_id = 1
  AND source_system = 'CRM'
  AND external_customer_id = 'C-004';
```

If no row exists, the application sends `INSERT`. Yet two workers can run concurrently:

```text
Worker A                          Worker B
-------------------------------   -------------------------------
SELECT: C-004 not found           SELECT: C-004 not found
Attempt INSERT C-004              Attempt INSERT C-004
One worker writes successfully    Other worker hits unique conflict
```

Without a proper `UNIQUE` constraint on the business key, both could write and create duplicates. `WHERE NOT EXISTS` in `INSERT ... SELECT` also does not protect against two concurrent transactions both seeing "not yet present".

### 16.1. Do ON CONFLICT and MERGE Offer the Same Guarantees?

Not by default. On PostgreSQL, `INSERT ... ON CONFLICT` is designed to handle conflicts against a matching unique index. `MERGE` relies on its `ON` condition, and under certain write races can raise a unique violation rather than automatically switching branches into an upsert-like update.

Therefore:

- Still create a unique constraint to protect the table.
- Feed only one source row per key.
- Design retries for appropriate concurrency errors.
- Do not assume `MERGE` is "universally atomic across arbitrary multi-table rules".

### 16.2. Isolation and Transaction Retries

Two transactions updating a set of multiple customers in different orders can encounter deadlocks or serialization conflicts, depending on isolation level and DBMS.

When retrying is needed, retry **the entire transaction**, not just a single statement in the middle when statements depend on each other's state. Retries must be bounded with a backoff strategy; source data and keys must be deterministic so retries do not create unintended side effects.

For full snapshots of the same tenant/source, you may need to serialize snapshot application using a watermark or appropriate scope lock, rather than letting two workers concurrently deactivate each other's records.

## 17. MERGE with Multiple Source Rows Matching One Target Row

Suppose an undeduplicated source has two `C-004` rows. If both try to update the same target row via `MERGE`, the DBMS may reject the statement because a single target row is affected multiple times. With PostgreSQL `ON CONFLICT DO UPDATE`, multiple source rows colliding on the same conflict target within one statement can also raise an error for affecting the same row twice.

**Therefore, the data preparation step is part of the synchronization algorithm, not an optional optimization.**

There are three distinct policies:

| Situation in Staging | Usually Appropriate Handling |
| --- | --- |
| Two duplicates, same key, same revision, same payload | Pick one to write current state |
| Same key, different revisions, source guarantees order | Pick latest revision for the state table |
| Same key/revision, conflicting payloads | Alert/quarantine; do not pick arbitrarily |
| Two distinct events for the same entity | Store by `event_id` if the goal is event history |
| Multiple line-item rows of the same order | Key by `line_id` or line grain; do not collapse by `order_id` |

A current-state table and an event-log table have **different grains**. Just because two events share a `customer_id` does not mean they are duplicates to drop.

## 18. Do Not Create "Multiple Matched Rows" via Faulty Source JOINs

Even if staging itself has only one row per business key, an extra `JOIN` inside `USING` can multiply rows.

For example, customer C-001 has three phone numbers in a side table. If you feed:

```sql
-- Structural example, not executed on the sample tables.
SELECT s.*
FROM stage_customer AS s
JOIN customer_phones AS p
    ON p.customer_id = s.customer_id;
```

into `MERGE`, one customer row can multiply into three source rows. To filter for "customers who have a phone number", use `EXISTS`; if you actually need phone data, collapse it to **one row per customer** using an explicit rule before syncing.

Merely slapping `SELECT DISTINCT` to hide row multiplication is not always valid: two records with differing values still exist, and dropping fields can lose information. You must define and protect grain upfront.

## 19. Synchronizing Parent and Child Tables

An order may have one row in `orders` but multiple rows in `order_items`. If the target must synchronize both:

- Parent table: business key is typically the order code within the source scope.
- Child table: business key must include the **order line ID** (`line_id`), not just the order ID.
- Upsert the parent table before inserting child rows if foreign keys exist.
- In a full snapshot of an order's lines, you can deactivate/delete **lines of that specific order** no longer in the source, without deleting lines of any other order.
- Parent/child operations should live inside a transaction ensuring consistency.

If an order has three line items and a `JOIN` multiplies `orders.total_amount` into three copies, `SUM(total_amount)` can be tripled. That is a **grain** bug, not a `SUM` bug.

### 19.1. Deletion Scope in the Child Table

If a batch only syncs order `ORD-1001`, the missing-line cleanup step must restrict to `order_id = ORD-1001`. Never delete every line item across the database that is absent from a **single order's** staging set.

This reasoning is identical to scoping tenant/source in the customer deactivation step.

## 20. Snapshots, Tombstones, and Preventing Stale Data Resurrection

Absence from a snapshot does not always signify a delete operation. Some systems send a **tombstone** or a `DELETE` event carrying its own revision:

```text
tenant=1, source=CRM, customer=C-003
operation=DELETE, revision=7
```

If you physically delete the target row, a late-arriving stale event at revision 5 could recreate the customer because the unique key no longer exists.

You can retain a tombstone record or a `deleted` status alongside the **highest revision seen**, so stale events cannot resurrect the entity. Deciding between physical delete, soft delete, or retaining tombstones depends on retention requirements, privacy regulations, and the source contract.

In full snapshots, **membership** state may also require tracking snapshot version independently of attribute revision, as analyzed in section 13.

## 21. Verifying Results with Reconciliation Metrics

After syncing as in section 10, run:

```sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE is_active) AS active_rows,
    COUNT(*) FILTER (WHERE NOT is_active) AS inactive_rows
FROM demo_customer_target_285
GROUP BY tenant_id, source_system
ORDER BY tenant_id, source_system;
```

Result:

| Tenant | Source | Total | Active | Inactive |
| ---: | --- | ---: | ---: | ---: |
| 1 | CRM | 5 | 4 | 1 |
| 1 | POS | 1 | 1 | 0 |
| 2 | CRM | 1 | 1 | 0 |

### 21.1. Verifying Key Uniqueness

```sql
SELECT
    tenant_id,
    source_system,
    external_customer_id,
    COUNT(*) AS copies
FROM demo_customer_target_285
GROUP BY tenant_id, source_system, external_customer_id
HAVING COUNT(*) > 1;
```

Expected result: **0 rows**. The unique constraint enforces this at write time; the query above serves as a reconciliation check.

### 21.2. Are Any Source Keys Missing from the Target?

```sql
SELECT s.external_customer_id
FROM demo_customer_ready_285 AS s
LEFT JOIN demo_customer_target_285 AS t
    ON t.tenant_id = s.tenant_id
   AND t.source_system = s.source_system
   AND t.external_customer_id = s.external_customer_id
WHERE t.customer_pk IS NULL
ORDER BY s.external_customer_id;
```

After a successful sync, the result must be empty. However, merely having the key in the target **does not prove** attribute values or revisions were updated correctly. Add payload comparison queries and revision statistics.

### 21.3. Row Count Does Not Equal Change Count

Example metrics summary:

```text
Staging rows in batch 10:              6
Distinct business keys in batch:       4
New keys:                              2
Updated keys:                          1
Matched unchanged keys:                1
Absent and deactivated keys:           1
Target rows before/after:              5 → 7
```

"6 rows received" does not mean "6 customers created". For operational pipelines, record received/rejected/valid-key/insert/update/no-op/stale/deactivated counts alongside the batch ID for traceability.

### 21.4. Monitoring Abnormal Shifts

If a snapshot normally holds millions of customers and suddenly contains only a few hundred, it may be a corrupted snapshot. A robust system sets alert thresholds when the deactivation ratio spikes unexpectedly, and requires additional confirmation before committing mass deletions.

Thresholds must be grounded in product behavior and real data; do not impose one universal percentage across all sources.

## 22. Performance and Stability of Synchronization

### 22.1. Index on the Business Key

The unique constraint:

```sql
UNIQUE (tenant_id, source_system, external_customer_id)
```

is normally backed by an index supporting target row lookups by the key tuple. Queries checking source and target should also keep join predicates on the **same data types and normalization rules**, avoiding arbitrary casts or column transformations that hinder index usage.

### 22.2. Batch Size

A single transaction loading millions of records can hold locks for a long time and generate heavy WAL/log volume. Splitting into smaller batches can help, but with a **full snapshot**, never deactivate absent rows after each micro-batch. Process absences **only after the entire snapshot is staged and verified**.

### 22.3. Estimating Impact Before Writing

The classification `CASE` query from section 6 can produce projected statistics:

```sql
WITH classified AS (
    SELECT
        CASE
            WHEN t.customer_pk IS NULL THEN 'INSERT'
            WHEN s.source_revision > t.source_revision THEN 'UPDATE'
            WHEN s.source_revision < t.source_revision THEN 'STALE'
            ELSE 'PRESENT_NOT_NEWER'
        END AS action
    FROM demo_customer_ready_285 AS s
    LEFT JOIN demo_customer_target_285 AS t
        ON t.tenant_id = s.tenant_id
       AND t.source_system = s.source_system
       AND t.external_customer_id = s.external_customer_id
)
SELECT action, COUNT(*) AS rows_count
FROM classified
GROUP BY action
ORDER BY action;
```

Run before writing to preview impact. This is **not an absolute guarantee** if another writer modifies the target between classification and application.

### 22.4. EXPLAIN and MERGE

PostgreSQL can use `EXPLAIN` to inspect an execution plan, whereas `EXPLAIN ANALYZE` actually executes the statement. For `INSERT`/`UPDATE`/`MERGE`, do not run `EXPLAIN ANALYZE` in production just to "take a look" because it can mutate data.

When testing safely on temporary data, you can wrap in a transaction with controlled rollback, though triggers and external side effects must still be considered.

## 23. Syntax Comparison Across SQL DBMSs

The core idea—**business key + unique constraint + matched/not matched policy**—is universal, though exact syntax differs.

| DBMS | Common Approach | Notes |
| --- | --- | --- |
| PostgreSQL | `INSERT ... ON CONFLICT`; `MERGE` since version 15 | ON CONFLICT unique resolution does not by default share identical contention semantics with MERGE |
| MySQL/InnoDB | `INSERT ... ON DUPLICATE KEY UPDATE` | Can detect conflicts across multiple unique keys; does not pick a conflict target like PostgreSQL |
| SQLite | `INSERT ... ON CONFLICT DO UPDATE` on supported versions | Do not confuse `INSERT OR REPLACE` with an in-place row UPDATE |
| SQL Server | `MERGE` or transactional UPDATE/INSERT | Requires careful locking/isolation and race handling |
| Oracle Database | `MERGE INTO ... USING ... ON ...` | Source must have deterministic matching; verify duplicates and version-specific semantics |

### 23.1. MySQL: ON DUPLICATE KEY UPDATE

```sql
-- MySQL, structural example, not executed on PostgreSQL:
INSERT INTO customers (
    tenant_id, external_customer_id, loyalty_points
)
VALUES (1, 'C-001', 12)
ON DUPLICATE KEY UPDATE
    loyalty_points = 12;
```

Check your MySQL version and syntax for referencing new row values when writing conditional updates. With multiple unique constraints, do not assume whichever key collided is always the **business key you intended to sync**.

### 23.2. SQLite: ON CONFLICT

```sql
-- SQLite 3.24.0+; conceptual structure:
INSERT INTO customers (
    tenant_id, external_customer_id, loyalty_points
)
VALUES (1, 'C-001', 12)
ON CONFLICT (tenant_id, external_customer_id)
DO UPDATE SET loyalty_points = excluded.loyalty_points;
```

SQLite's `INSERT OR REPLACE` carries delete-and-reinsert semantics that affect foreign keys and triggers; do not treat it as an exact equivalent of an in-place upsert.

### 23.3. SQL Server: MERGE

```sql
-- SQL Server, structural example on existing tables:
MERGE dbo.customers AS t
USING dbo.customer_stage AS s
ON (
    t.tenant_id = s.tenant_id
    AND t.external_customer_id = s.external_customer_id
)
WHEN MATCHED
     AND s.source_revision > t.source_revision
THEN UPDATE SET
    t.loyalty_points = s.loyalty_points,
    t.source_revision = s.source_revision
WHEN NOT MATCHED BY TARGET
THEN INSERT (
    tenant_id, external_customer_id,
    loyalty_points, source_revision
)
VALUES (
    s.tenant_id, s.external_customer_id,
    s.loyalty_points, s.source_revision
);
```

SQL Server supports `WHEN NOT MATCHED BY SOURCE` in appropriate scenarios, but using a delete/deactivate branch without proper scope filtering can cause **unintended mass changes**. Consider concurrency characteristics and exact version behavior.

### 23.4. Oracle Database: MERGE

```sql
-- Oracle, structural example:
MERGE INTO customers t
USING customer_stage s
ON (
    t.tenant_id = s.tenant_id
    AND t.external_customer_id = s.external_customer_id
)
WHEN MATCHED THEN
    UPDATE SET
        t.loyalty_points = s.loyalty_points
    WHERE s.source_revision > t.source_revision
WHEN NOT MATCHED THEN
    INSERT (
        tenant_id, external_customer_id,
        loyalty_points, source_revision
    )
    VALUES (
        s.tenant_id, s.external_customer_id,
        s.loyalty_points, s.source_revision
    );
```

Syntax restrictions, placement of update predicates, and locking mechanisms depend on Oracle and its version. When migrating systems, do not merely rename keywords—verify duplicate handling, `NULL`s, transactions, and contention.

## 24. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Choosing only external ID, omitting tenant/source | Two distinct entities get merged | Properly scoped composite key |
| Having only a surrogate primary key | Same entity gets inserted multiple times | UNIQUE business key |
| Relying on `NOT EXISTS` without UNIQUE | Two workers both see absence | Unique constraint and conflict handling |
| Using `DO NOTHING` for updatable data | Valid newer updates are dropped | Version-conditioned upsert |
| Unconditional `DO UPDATE` on replay | Touches `updated_at`, triggers, or overwrites backward | Block older/equal revisions |
| Picking last source row without checking | Masks equal-revision conflicts | Quarantine and rule-based deduplication |
| Feeding multiple source rows matching one target into MERGE | Cardinality error or engine-dependent undefined behavior | One source row per business key |
| Putting revision check in `MERGE ON` | Existing rows get treated as not matched | Put revision check in `WHEN MATCHED AND` |
| Deleting target rows absent from a delta | Valid data gets lost | Delete only on verified full snapshots |
| Omitting tenant/source scope on deletion | Deactivates out-of-scope data | Filter target by scope |
| Running an old snapshot after a new snapshot | Deactivates valid newer records | Source snapshot watermark |
| Lacking a reactivation mechanism | Reappearing customers stay inactive | Separate membership from attribute revision |
| Unconditionally using `COALESCE(email_new,email_old)` | Cannot explicitly clear email | Distinguish omitted field from explicit NULL |
| Allowing business key to be NULL | Standard UNIQUE does not protect as expected | NOT NULL and source validation |
| Joining staging with a one-to-many child table | Multiplies rows before MERGE | Control grain / use EXISTS |
| Parent write succeeds while child write fails | Inconsistent multi-table state | Transactions and foreign keys |
| Calling external APIs/emails on every replay | Duplicate side effects even if DB has no duplicates | Outbox / action idempotency |
| Ignoring payload diffs at equal revision | Hides data conflicts | NULL-safe comparison and alerting |
| Using `MAX(id)` or sequence gaps | Miscounts records | Reconcile by business key |
| Treating `MERGE` as immunity against all races | Can still hit unique violations/deadlocks | UNIQUE, isolation, and retries |

## 25. Hands-On Exercises with Answers

The exercises below use `demo_customer_target_285`, `demo_customer_stage_285`, and `demo_customer_ready_285`, unless noted as a separate example.

### Exercise 1 — Which key identifies a customer?

There are three rows `(1,CRM,C-001)`, `(1,POS,C-001)`, and `(2,CRM,C-001)`. Are they the same customer?

**Answer:** No, under this lesson's contract. The key is `(tenant_id,source_system,external_customer_id)`, so these are three distinct keys.

### Exercise 2 — Row count vs. key count in batch 10

```sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT (
        tenant_id, source_system, external_customer_id
    )) AS business_keys
FROM demo_customer_stage_285
WHERE batch_id = 10;
```

**Answer:** `source_rows=6`, `business_keys=4`. C-002 and C-004 each appear twice.

### Exercise 3 — Why is C-002 not updated?

Ready source has C-002 revision 3, and target already has revision 3. What does `EXCLUDED.source_revision > t.source_revision` evaluate to?

**Answer:** False, so no UPDATE occurs. In the sample data, equal revisions also have identical content, so keeping it unchanged is right.

### Exercise 4 — Which branch does C-001 take?

C-001 already exists at revision 1; source sends revision 2 with 12 points and name An Nguyen.

**Answer:** `MATCHED` then `UPDATE`; no second `customer_pk` is added.

### Exercise 5 — Who are the two new customers?

**Answer:** C-004 and C-005 of tenant 1 / CRM. After syncing, total target rows increase from 5 to 7.

### Exercise 6 — Is C-003 deleted in a delta?

**Answer:** No. Absence from a delta does not prove a customer ceased to exist. Deactivation happens only when a qualified full snapshot arrives and policy allows it.

### Exercise 7 — After the full snapshot, how many active customers remain?

**Answer:** 7 target customers total, of which 6 are active and C-003 is inactive. The two customers in tenant 1/POS and tenant 2/CRM remain untouched.

### Exercise 8 — Mistake of putting revision in ON

```sql
-- Illustrating the mistake only:
ON (
    t.external_customer_id = s.external_customer_id
    AND s.source_revision > t.source_revision
)
```

Why can this go wrong?

**Answer:** When the revision is equal or older, an existing target row can be treated as not matched, causing the INSERT branch to attempt a duplicate insert. Furthermore, omitting tenant/source makes the key too narrow.

### Exercise 9 — Duplicate source rows with equal revision

C-004 appears twice identically. What happens if both are passed directly to `ON CONFLICT DO UPDATE`?

**Answer:** It can raise an error because the same target row would be affected more than once in a single statement. You must prepare one valid row per key before writing.

### Exercise 10 — Same revision, conflicting payload

Two rows for C-004 revision 1 have points 0 and 9 respectively. Can we just pick the row with the larger `source_row_no`?

**Answer:** Only if the source contract explicitly authorizes that ordering to resolve conflicts. By default, alert/quarantine because the same identity and revision have inconsistent state.

### Exercise 11 — NULL in the business key

With a standard PostgreSQL unique constraint, if `external_customer_id` allows `NULL`, can `NULL` appear in multiple rows?

**Answer:** Yes. Since it is a mandatory key, declare it `NOT NULL` and validate incoming source data.

### Exercise 12 — What does NULL in email mean?

A new source record contains `email=NULL`. Should you use `email=COALESCE(EXCLUDED.email,t.email)`?

**Answer:** Only if `NULL` means "no email update sent". If the source intends to **clear the email**, you must assign `NULL` and provide a way to distinguish an omitted field from a field sent with a NULL value.

### Exercise 13 — Replaying an older snapshot

Snapshot 11 added C-006. Later, snapshot 10 arrives late without C-006. Should you run snapshot 10's `UPDATE ... NOT EXISTS`?

**Answer:** No. You need a watermark/snapshot sequence to prevent an older snapshot from deactivating rows confirmed by a newer snapshot.

### Exercise 14 — Inactive customer reappearing

C-003 is inactive at revision 1. A newer snapshot contains C-003 at revision 1 with unchanged content. Will a statement that only UPDATEs on a higher revision reactivate it?

**Answer:** No. Snapshot membership is a different state from attribute revision; if policy allows, you need a reactivation step guarded by latest-snapshot checks.

### Exercise 15 — Matching only by external ID

Why can `t.external_customer_id=s.external_customer_id` update the wrong customer?

**Answer:** The same code can exist in another tenant or source system. You must join on the full business key.

### Exercise 16 — Why can't MERGE replace all validation checks?

**Answer:** `MERGE` does not automatically identify the business key, pick the latest source record, know delta vs. full snapshot semantics, or guarantee every concurrency strategy. You still need staging, unique constraints, version predicates, and transactions.

### Exercise 17 — Late-arriving stale record

Target has C-001 revision 4. Source sends revision 2. With `ON CONFLICT ... WHERE EXCLUDED.source_revision > t.source_revision`, what happens?

**Answer:** No update occurs; data is not overwritten backward from revision 4 to revision 2.

### Exercise 18 — A snapshot belonging only to tenant 1 / CRM

What is wrong with running `UPDATE ... NOT EXISTS` without filtering `t.tenant_id=1 AND t.source_system='CRM'`?

**Answer:** It can deactivate all customers of other tenants or the POS system because they are absent from the tenant 1 / CRM snapshot. You must scope the **target side** to the snapshot's coverage.

### Exercise 19 — One order with multiple line items

An order has three `order_items`. If you `MERGE` customers/orders on a source joined with those three lines, what can happen?

**Answer:** One target key has three matched source rows, which can cause a multi-affect error or data multiplication. Normalize the grain and upsert parent and child using their respective keys.

### Exercise 20 — Retrying after commit

A worker commits successfully but loses connection before acknowledging completion; the queue redelivers the batch. What is needed for safe retries?

**Answer:** Business keys and unique constraints, version/no-op rules, batch idempotency/watermarks, and control over external side effects. The database avoiding duplicate rows does not guarantee external emails or APIs are not called twice.

## 26. Synchronization Design Checklist

Before implementation, answer the following questions:

1. **What does one target row represent?** Current customer, order, order line, or event?
2. **What is the complete business key?** Is there a tenant, source, document type, or namespace?
3. **Is the key stable?** Can IDs change or be reused?
4. **Are UNIQUE and NOT NULL in place?** Are `NULL` semantics, collation, and key normalization understood?
5. **Is the source a delta or a full snapshot?** If a snapshot, what are the scope and completeness criteria?
6. **Can the source contain multiple rows per key?** If so, conflict detection and revision selection are needed.
7. **What is the winning rule on match?** Source revision, status, column-level ownership, or another rule?
8. **How should late-arriving stale records be handled?** Do not overwrite backward, yet log source errors if applicable.
9. **What about equal revision with differing payloads?** Do not ignore silently.
10. **What does NULL in the payload mean?** Value to clear, or field omitted from a patch?
11. **Should target-only rows be processed?** Only for the latest, properly scoped full snapshot.
12. **Is snapshot sequence controlled?** An older batch must not deactivate members of a newer batch.
13. **Are there reactivation cases?** Membership and attribute version may differ.
14. **Are there concurrent writers?** Use unique constraints, isolation/retries, and scope locks when necessary.
15. **Are there parent/child tables or external side effects?** Transactions and additional idempotency are needed.
16. **Are source rows, distinct keys, inserts/updates/no-ops/inactives reconciled?**
17. **Have edge cases been tested?** Empty source, missing key, intra-batch duplicates, stale, equal-revision conflict, older snapshot, other tenant, retry.
18. **Have actual DBMS syntax and behavior been verified?** `MERGE`, `ON CONFLICT`, and concurrency limits are not completely identical.

## 27. Summary

When records may already exist, **do not think of synchronization merely as "UPDATE if present, INSERT otherwise"**. A sound pipeline starts by defining identity, scope, and source completeness; next comes handling duplicates, versions, and conflicts; finally, you choose `ON CONFLICT` or `MERGE` to write to the target.

**`ON CONFLICT` executes insert-or-update backed by a unique constraint; `MERGE` expresses matched/not matched branches; yet business keys, transactions, snapshot sequences, and deletion policies are what determine whether post-sync data is truly accurate.**

A reload must yield predictable results, an older record must not overwrite a newer one, and an incomplete snapshot must never silently wipe out customers across the entire system.


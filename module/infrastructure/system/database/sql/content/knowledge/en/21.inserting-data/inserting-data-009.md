# Controlled Reloading with Business Keys and Unique Constraints

In real-world systems, the exact same batch of data can arrive multiple times. A webhook receiver might receive duplicate deliveries because the sender timed out before seeing an acknowledgment; an ETL job might restart after a network error; a transaction file might be re-imported to fix records; or two workers might try writing the same order simultaneously.

If every delivery runs an unconditional `INSERT`, the target table ends up holding multiple rows representing the **exact same business entity**:

```text
Load 1: order WEB / ORD-1001 → one row
Load 2: order WEB / ORD-1001 → adds a duplicate row
Load 3: order WEB / ORD-1001 → adds another duplicate row
```

As a result, reports count three orders instead of one, revenue gets triple-counted, and foreign keys from other tables no longer have a single authoritative record to reference.

The goal of **controlled reloading** is that re-processing the same business data neither inflates entity counts nor alters state unintentionally. In Database SQL, this rests on four pillars:

1. **Business keys** defining who/what an entity is.
2. **Unique constraints/indexes (`UNIQUE`)** so the database enforces uniqueness even under concurrent writes.
3. **Conflict-handling policies**: skip, update, reject, or quarantine for review.
4. **Version and transaction controls** so late-arriving data or replays never overwrite newer state.

This lesson belongs to the **Inserting Data** chapter of Database SQL. Examples run sequentially in **PostgreSQL**. Differences across MySQL, SQL Server, SQLite, and Oracle are covered separately; never assume all DBMSs share identical `UPSERT` syntax.

## 1. What Does “Safe Reloading” Mean?

In data engineering, we want operations to be **idempotent**: running the same operation again with the same input produces the same intended business state.

Visualize loading batch B:

```text
State T before loading
        │
        ├── First load of B → State T'
        │
        └── Reloading exact same B onto T' → Still T'
```

More concisely, if `Load` is the state-transition function:

\[
Load(Load(T, B), B) = Load(T, B)
\]

This equality describes **business-relevant state**, such as the set of orders, amounts, statuses, and source revisions. It does not automatically mean every physical database artifact stays identical: auto-increment sequences may still consume numbers, logs may record retry attempts, and triggers or external services may produce side effects unless guarded separately.

### 1.1. Three Scenarios to Distinguish

Suppose the order key is `(source_system, external_order_id)`:

| Input | Already in Target? | Desired Behavior |
|---|---|---|
| Brand-new order | No | Insert one row |
| Same order, same version and payload | Yes | Create no duplicate; normally skip updating |
| Same order, newer valid version | Yes | Update that exact row per rules |
| Same order, older version arriving late | Yes | Do not overwrite newer version |
| Same key and version, different content | Yes | Flag data conflict; never silently pick one |
| Missing business key | Entity unidentifiable | Reject or route to quarantine |

Here, “controlled” means not only **preventing duplicate inserts**, but also acting accurately when incoming rows represent **genuine updates**.

### 1.2. “At Least Once” Does Not Mean “Exactly Once”

Many messaging systems guarantee at-least-once delivery: consumers may receive an event **one or more times**. The database can collapse repeated deliveries into **one consistent state** using keys and unique constraints.

However, an `INSERT ... ON CONFLICT` statement **does not automatically make the entire pipeline “exactly once.”** If that same event also sends emails, charges cards, pushes notifications, or calls external APIs, those side effects must be guarded separately via action idempotency keys, transactional outboxes, or acknowledgment protocols.

## 2. Business Keys, Surrogate Keys, and Data Grain

**Grain** defines what a single row in a table represents—an entity or an event. Before inserting data, state clearly what one row means.

Examples:

- `orders` table: one row per **order from a source system**.
- `order_items` table: one row per **line item of an order**.
- `payments` table: one row per **payment transaction**.
- `daily_sales` table: one row per **day–store–currency**.

A key valid for `orders` is not necessarily valid for `payments`. If one order has three separate payments, enforcing unique `order_id` on the payments table drops two legitimate transactions.

### 2.1. Surrogate Keys Do Not Prevent Business Duplicates

A table may have an auto-generated primary key:

```sql
CREATE TABLE orders_example (
    order_pk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_order_id TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
);
```

`order_pk` ensures **no two rows share the same primary key**. Yet the database still permits:

```text
order_pk = 1, external_order_id = ORD-1001
order_pk = 2, external_order_id = ORD-1001
order_pk = 3, external_order_id = ORD-1001
```

Three distinct surrogate keys do not prove three distinct orders. Whenever `external_order_id` identifies a business entity, enforce an appropriate **`UNIQUE`** constraint on it or on the full composite key.

### 2.2. Business Keys Can Span Multiple Columns

Order code `ORD-1001` might be issued independently by both `WEB` and `POS`. Putting `UNIQUE` solely on `external_order_id` would cause **false collisions** between two valid orders.

The right key for this domain is:

```text
(source_system, external_order_id)
```

Example:

| `source_system` | `external_order_id` | Same Entity? |
|---|---|---|
| WEB | ORD-1001 | First order |
| POS | ORD-1001 | Second order; does not collide with WEB order |
| WEB | ORD-1001 | Replay of the first order |

A multi-tenant system may need `(tenant_id, source_system, external_order_id)`. The **uniqueness scope** must be specified in the data contract—never guessed from a column named `id`.

### 2.3. Characteristics of a Good Business Key

A key should be:

- **Uniquely identifying** one entity within its defined scope.
- **Stable** across changes to descriptive attributes.
- **Reproducible** from incoming payloads on reload.
- **Never reused** for a different entity unless scoped by an additional discriminator.
- Governed by clear rules for **case sensitivity, whitespace, formatting, and `NULL`**.

Emails, person names, and street addresses are usually **poor stable keys** for customer entities: they change or lack uniqueness. Upstream transaction IDs, event IDs, or contract-guaranteed source IDs fit far better.

## 3. UNIQUE Is the Final Guard Against Duplicate Writes

In PostgreSQL, declare both the surrogate key and the business key:

```sql
CREATE TEMP TABLE demo_orders_269 (
    order_pk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system TEXT NOT NULL,
    external_order_id TEXT NOT NULL,
    customer_ref TEXT NOT NULL,
    order_total NUMERIC(12, 2) NOT NULL CHECK (order_total >= 0),
    order_state TEXT NOT NULL
        CHECK (order_state IN ('pending', 'paid', 'cancelled', 'refunded')),
    source_revision INTEGER NOT NULL CHECK (source_revision >= 1),
    source_changed_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_demo_orders_269_business
        UNIQUE (source_system, external_order_id)
);
```

Both constraints serve complementary goals:

| Component | Role |
|---|---|
| `PRIMARY KEY(order_pk)` | Technical ID for internal foreign references |
| `UNIQUE(source_system, external_order_id)` | Prevents two rows for the same business order |
| `NOT NULL` on key columns | Prevents missing identifier parts |
| `CHECK(order_total >= 0)` | Protects sample value range |
| `CHECK(order_state IN (...))` | Protects allowed statuses |
| `source_revision` | Compares versions when updates arrive |

### 3.1. UNIQUE Catches Duplicates Directly at the Database

After inserting one row:

```sql
INSERT INTO demo_orders_269 (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1001', 'C-01',
    120.00, 'paid', 1, TIMESTAMPTZ '2025-06-01 09:00:00+00'
);
```

Trying to insert the same key again via plain `INSERT`:

```sql
-- INTENTIONALLY TRIGGERS UNIQUE ERROR; run only if you want to observe the error.
INSERT INTO demo_orders_269 (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1001', 'C-01',
    120.00, 'paid', 1, TIMESTAMPTZ '2025-06-01 09:00:00+00'
);
```

PostgreSQL rejects it for violating `uq_demo_orders_269_business`. This is **correct behavior**: the database refuses to duplicate an existing entity.

In the full lab below, we will recreate temp tables on a clean session or continue from the seeded state; the error snippet above solely illustrates the constraint and is **not a required step in the sample ingestion pipeline**.

### 3.2. Why Not Use SELECT MAX(order_pk) + 1?

The auto-generated `order_pk` does not identify business orders. Generating keys with:

```sql
SELECT MAX(order_pk) + 1 FROM demo_orders_269;
```

neither stops two concurrent sessions from picking the same number nor stops `WEB/ORD-1001` from being re-inserted. Use DBMS identity/sequences for surrogate keys, and `UNIQUE` on business keys to prevent **business duplicates**.

## 4. Why “Check Then INSERT” Fails Under Concurrency

A common pattern:

```sql
INSERT INTO demo_orders_269 (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
SELECT
    'WEB', 'ORD-2001', 'C-10',
    50.00, 'pending', 1,
    TIMESTAMPTZ '2025-06-01 10:00:00+00'
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_269 AS t
    WHERE t.source_system = 'WEB'
      AND t.external_order_id = 'ORD-2001'
);
```

This avoids duplicates in simple single-threaded runs, yet **is unsafe on its own**.

Two concurrent transactions can execute like this:

```text
Session A                           Session B
--------------------------------    --------------------------------
Checks: ORD-2001 absent
                                    Checks: ORD-2001 absent
Attempts INSERT
                                    Attempts INSERT
COMMIT                              Attempts duplicate write → requires UNIQUE
```

Both sessions simultaneously see “absent.” Without a unique constraint, two duplicate rows get written. With `UNIQUE`, the database resolves the collision; the second writer blocks and fails.

**Principle:** `NOT EXISTS` is useful for filtering absent rows, yet **never replaces a unique constraint** under concurrent writers.

## 5. Three Policies When an Existing Business Key Collides

Choose a policy before writing SQL.

### 5.1. Reject and Fail

```sql
INSERT INTO demo_orders_269 (...)
VALUES (...);
```

Fits when duplicates indicate abnormal upstream behavior that must halt the batch for investigation. `UNIQUE` protects the table.

### 5.2. Skip If Already Present: Insert-If-Absent

PostgreSQL:

```sql
INSERT INTO demo_orders_269 (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1001', 'C-01',
    120.00, 'paid', 1, TIMESTAMPTZ '2025-06-01 09:00:00+00'
)
ON CONFLICT (source_system, external_order_id)
DO NOTHING;
```

If the key is absent, the row inserts. If the key exists, no extra row is added.

This implements **“keep existing as-is.”** It will not update old values if a newer input carries a revised amount or status.

### 5.3. Update When a Newer Version Arrives: Upsert

```sql
INSERT INTO demo_orders_269 AS t (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1001', 'C-01',
    125.00, 'paid', 2, TIMESTAMPTZ '2025-06-02 07:00:00+00'
)
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    customer_ref = EXCLUDED.customer_ref,
    order_total = EXCLUDED.order_total,
    order_state = EXCLUDED.order_state,
    source_revision = EXCLUDED.source_revision,
    source_changed_at = EXCLUDED.source_changed_at,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_revision > t.source_revision;
```

In PostgreSQL:

- `ON CONFLICT (source_system, external_order_id)` picks the unique key for conflict detection.
- `EXCLUDED` holds the candidate row **proposed for insertion**.
- `t` aliases the existing row in the target table.
- `DO UPDATE SET` modifies the target row upon conflict.
- `WHERE EXCLUDED.source_revision > t.source_revision` applies the update only if the incoming version is strictly newer.

If an incoming row has an equal or older `source_revision`, `DO UPDATE` **performs no update**. Note this `WHERE` sits inside the **conflict branch**; it never blocks inserting brand-new keys.

## 6. Choosing an Update Policy Is More Than “Last One Wins”

When a business key already exists, several rules may apply:

| Scenario | Appropriate Rule in Many Domains |
|---|---|
| New row has higher revision | Update if source guarantees monotonic per-entity revisions |
| Same revision and identical payload | No-op |
| Same revision but different payload | Flag error / route to anomaly queue |
| Older revision arrives after newer one | Ignore or log as late-arriving event |
| Deleted/cancelled record | Update status or store tombstone per design |
| Legitimate business key rename | Use an identity mapping/migration table, never treat blindly as a new order |
| Source sends full fresh snapshot | Reconcile state from verified snapshot, distinct from single-event handling |

Not every source supplies a reliable `source_revision`. If you only have `source_changed_at`, clarify precision, time zones, ties at identical timestamps, and whether the source clock is genuinely monotonic.

Whenever the upstream system supplies a **monotonic per-key version number**, using it to block stale overwrites is far more reliable than relying on destination arrival timestamps.

## 7. Creating a Staging Table for Controlled Batch Loading

Reloading pipelines usually have two layers:

```text
File / API / Webhook
          │
          ▼
    Staging / Landing
          │
          ├── Validate schema and value ranges
          ├── Normalize keys per data contract
          ├── Detect intra-batch duplicates
          └── Select one valid row per key
          │
          ▼
    INSERT ... ON CONFLICT
          │
          ▼
    Target table with business UNIQUE key
```

Staging captures incoming rows with `batch_id` and source line position. We do **not** place `UNIQUE(source_system, external_order_id)` on staging, because we often need to **inspect intra-batch duplicates** before deciding how to resolve them.

### 7.1. Staging Table

```sql
CREATE TEMP TABLE demo_stage_orders_269 (
    batch_id INTEGER NOT NULL,
    source_row_no INTEGER NOT NULL,
    source_system TEXT NOT NULL,
    external_order_id TEXT NOT NULL,
    customer_ref TEXT NOT NULL,
    order_total NUMERIC(12, 2) NOT NULL CHECK (order_total >= 0),
    order_state TEXT NOT NULL
        CHECK (order_state IN ('pending', 'paid', 'cancelled', 'refunded')),
    source_revision INTEGER NOT NULL CHECK (source_revision >= 1),
    source_changed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, source_row_no)
);
```

`(batch_id, source_row_no)` identifies an **import line**, not an order's business key. Multiple source lines may still refer to the same order.

### 7.2. Loading Batch 1: Four Business Orders

```sql
INSERT INTO demo_stage_orders_269 (
    batch_id, source_row_no, source_system, external_order_id,
    customer_ref, order_total, order_state,
    source_revision, source_changed_at
)
VALUES
    (1, 1, 'WEB', 'ORD-1001', 'C-01', 120, 'paid',
        1, TIMESTAMPTZ '2025-06-01 09:00:00+00'),
    (1, 2, 'WEB', 'ORD-1002', 'C-02', 80, 'pending',
        1, TIMESTAMPTZ '2025-06-01 10:00:00+00'),
    (1, 3, 'POS', 'ORD-1001', 'C-09', 200, 'paid',
        1, TIMESTAMPTZ '2025-06-01 11:00:00+00'),
    (1, 4, 'WEB', 'ORD-1003', 'C-03', 50, 'paid',
        1, TIMESTAMPTZ '2025-06-01 12:00:00+00');
```

Both `ORD-1001` rows from `WEB` and `POS` represent **two distinct orders** because `source_system` is part of the business key.

### 7.3. Loading Batch 2: Updates, Intra-Batch Duplicates, and New Orders

```sql
INSERT INTO demo_stage_orders_269 (
    batch_id, source_row_no, source_system, external_order_id,
    customer_ref, order_total, order_state,
    source_revision, source_changed_at
)
VALUES
    (2, 1, 'WEB', 'ORD-1001', 'C-01', 125, 'paid',
        2, TIMESTAMPTZ '2025-06-02 07:00:00+00'),
    (2, 2, 'WEB', 'ORD-1002', 'C-02', 80, 'pending',
        1, TIMESTAMPTZ '2025-06-01 10:00:00+00'),
    (2, 3, 'WEB', 'ORD-1004', 'C-04', 75, 'pending',
        1, TIMESTAMPTZ '2025-06-02 08:00:00+00'),
    (2, 4, 'POS', 'ORD-1001', 'C-09', 190, 'refunded',
        2, TIMESTAMPTZ '2025-06-02 09:00:00+00'),
    (2, 5, 'WEB', 'ORD-1001', 'C-01', 125, 'paid',
        2, TIMESTAMPTZ '2025-06-02 07:00:00+00');
```

Batch 2 contains **five source rows** yet only **four distinct business keys**, because rows `(2,1)` and `(2,5)` are identical duplicates of `WEB/ORD-1001`.

### 7.4. Loading Batch 3: Late-Arriving Older Event

```sql
INSERT INTO demo_stage_orders_269 (
    batch_id, source_row_no, source_system, external_order_id,
    customer_ref, order_total, order_state,
    source_revision, source_changed_at
)
VALUES
    (3, 1, 'WEB', 'ORD-1001', 'C-01', 115, 'pending',
        1, TIMESTAMPTZ '2025-05-31 15:00:00+00');
```

Batch 3 simulates a **revision 1** message arriving after the target already holds **revision 2**. Our policy requires **not overwriting** the newer state with the older message.

## 8. Detecting Intra-Batch Duplicates Before UPSERT

Before writing to the target, inspect how many rows each key has in the batch:

```sql
SELECT
    batch_id,
    source_system,
    external_order_id,
    COUNT(*) AS source_rows,
    MIN(source_revision) AS min_revision,
    MAX(source_revision) AS max_revision
FROM demo_stage_orders_269
WHERE batch_id = 2
GROUP BY batch_id, source_system, external_order_id
HAVING COUNT(*) > 1
ORDER BY source_system, external_order_id;
```

Result:

| `batch_id` | `source_system` | `external_order_id` | `source_rows` | Revision |
|---:|---|---|---:|---|
| 2 | WEB | ORD-1001 | 2 | 2 |

### 8.1. Duplicate Keys Do Not Always Mean Identical Payloads

Two rows sharing a key can be:

- **Exact duplicates:** same revision, same business attributes; safe to pick one.
- **Multiple valid versions:** revisions 1 and 2 in the same batch; pick highest revision when targeting a current-state table.
- **Same-version conflict:** same key and revision, yet different amount or status; never pick one silently.

PostgreSQL query to detect **same revision, differing payload** in staging:

```sql
SELECT
    a.batch_id,
    a.source_system,
    a.external_order_id,
    a.source_revision,
    a.source_row_no AS first_row,
    b.source_row_no AS second_row
FROM demo_stage_orders_269 AS a
JOIN demo_stage_orders_269 AS b
    ON b.batch_id = a.batch_id
   AND b.source_system = a.source_system
   AND b.external_order_id = a.external_order_id
   AND b.source_revision = a.source_revision
   AND b.source_row_no > a.source_row_no
WHERE
    ROW(a.customer_ref, a.order_total, a.order_state, a.source_changed_at)
    IS DISTINCT FROM
    ROW(b.customer_ref, b.order_total, b.order_state, b.source_changed_at)
ORDER BY a.batch_id, a.source_system, a.external_order_id;
```

On our sample data, this returns **0 rows**, since both batch 2 duplicates are identical. If any rows appear, **quarantine** them or fail the batch per policy rather than letting `ROW_NUMBER` mask the discrepancy.

### 8.2. Deterministically Selecting One Row per Business Key

Use `ROW_NUMBER()`:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, external_order_id
            ORDER BY source_revision DESC, source_row_no DESC
        ) AS rn
    FROM demo_stage_orders_269 AS s
    WHERE batch_id = 2
)
SELECT
    source_system,
    external_order_id,
    source_revision,
    order_total,
    order_state
FROM ranked
WHERE rn = 1
ORDER BY source_system, external_order_id;
```

This yields **four rows**: `POS/ORD-1001`, `WEB/ORD-1001`, `WEB/ORD-1002`, and `WEB/ORD-1004`.

`ORDER BY source_revision DESC` selects the highest revision. `source_row_no DESC` provides a **deterministic intra-batch tie-breaker**, though it should only run after verifying same-revision rows do not conflict. “Last row in file” does not automatically confer correctness.

## 9. Why Deduplicate Within the Batch Before ON CONFLICT DO UPDATE?

PostgreSQL forbids a single `INSERT ... ON CONFLICT DO UPDATE` from modifying **the same target row multiple times** nondeterministically.

Feeding both batch 2 copies of `WEB/ORD-1001` straight into `INSERT ... DO UPDATE` triggers an error like **cannot affect row a second time**.

`UNIQUE` blocks duplicate rows in the target table, yet **does not automatically turn duplicate source rows in one statement into a valid business choice**.

Therefore, for a current-state upsert pipeline:

1. Validate batch quality.
2. Select **one valid row per business key**.
3. Run `INSERT ... ON CONFLICT DO UPDATE` into the target table.
4. Reconcile outcomes by key.

If your domain requires **storing every event** instead of current state, do not collapse by entity key; key the event table by `event_id` or a unique event identifier. This lesson primarily covers **current-state** tables.

## 10. Complete Loading Workflow with PostgreSQL UPSERT

Tables `demo_orders_269` and `demo_stage_orders_269` were created in Sections 3 and 7. To replay batches easily, define a `PREPARE`d statement taking `batch_id`.

### 10.1. Prepare the Controlled Load Query

```sql
PREPARE load_demo_batch_269(integer) AS
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.source_system, s.external_order_id
            ORDER BY s.source_revision DESC, s.source_row_no DESC
        ) AS rn
    FROM demo_stage_orders_269 AS s
    WHERE s.batch_id = $1
)
INSERT INTO demo_orders_269 AS t (
    source_system,
    external_order_id,
    customer_ref,
    order_total,
    order_state,
    source_revision,
    source_changed_at
)
SELECT
    source_system,
    external_order_id,
    customer_ref,
    order_total,
    order_state,
    source_revision,
    source_changed_at
FROM ranked
WHERE rn = 1
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    customer_ref = EXCLUDED.customer_ref,
    order_total = EXCLUDED.order_total,
    order_state = EXCLUDED.order_state,
    source_revision = EXCLUDED.source_revision,
    source_changed_at = EXCLUDED.source_changed_at,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_revision > t.source_revision
RETURNING
    source_system,
    external_order_id,
    order_total,
    order_state,
    source_revision;
```

Layer by layer:

- `ranked` numbers rows per **business key**, prioritizing highest source revision.
- `WHERE rn = 1` passes exactly one row per key to `INSERT`.
- `ON CONFLICT` leverages the target's `UNIQUE(source_system, external_order_id)`.
- Absent keys insert new rows.
- Existing keys run `DO UPDATE` only if the incoming revision exceeds the stored revision.
- `RETURNING` outputs rows **actually inserted or updated**; conflicting rows failing the `WHERE` guard are omitted from `RETURNING`.

This query trusts **source revision** to order updates. Without a reliable source revision, never substitute staging's `source_row_no`, since line order inside one batch says nothing about cross-batch update chronology.

### 10.2. Execute Batch 1

```sql
EXECUTE load_demo_batch_269(1);
```

Batch 1 inserts four business keys:

| `source_system` | `external_order_id` | `order_total` | `order_state` | `revision` |
|---|---|---:|---|---:|
| POS | ORD-1001 | 200 | paid | 1 |
| WEB | ORD-1001 | 120 | paid | 1 |
| WEB | ORD-1002 | 80 | pending | 1 |
| WEB | ORD-1003 | 50 | paid | 1 |

Display order from `RETURNING` is not guaranteed; the table above is sorted by key for readability.

Check current state:

```sql
SELECT
    source_system, external_order_id, order_total,
    order_state, source_revision
FROM demo_orders_269
ORDER BY source_system, external_order_id;
```

Result has **4 rows**.

### 10.3. Reload Batch 1

```sql
EXECUTE load_demo_batch_269(1);
```

Every key already exists with `source_revision = 1`. The guard:

```sql
WHERE EXCLUDED.source_revision > t.source_revision
```

evaluates to false for every row, so zero rows update and `RETURNING` returns **empty**. The target table still holds **4 orders**.

By inspecting target row counts, we verify zero business duplicates were added. When evaluating deeper idempotency, also check `updated_at`, triggers, logs, and external effects per pipeline contract.

### 10.4. Load Batch 2

```sql
EXECUTE load_demo_batch_269(2);
```

After selecting one representative row per key, Batch 2 has four keys:

- `WEB/ORD-1001`: revision 2 > 1 → updates total from 120 to 125.
- `WEB/ORD-1002`: revision 1 = 1 → left untouched.
- `WEB/ORD-1004`: absent key → inserted as new.
- `POS/ORD-1001`: revision 2 > 1 → updates total from 200 to 190 and status from `paid` to `refunded`.

Hence `RETURNING` outputs **3 changed rows**, and the target holds **5 business keys**.

### 10.5. Reload Batch 2

```sql
EXECUTE load_demo_batch_269(2);
```

Every involved key already holds the batch's highest revision. Nothing newer arrives, so `RETURNING` emits **0 rows** and the target stays at **5 orders**.

### 10.6. Load Late-Arriving Batch 3

```sql
EXECUTE load_demo_batch_269(3);
```

`WEB/ORD-1001` is at revision 2, while Batch 3 carries revision 1. The stale event does not overwrite total 125 or status `paid`. `RETURNING` emits **0 rows**.

### 10.7. Final Result Table

```sql
SELECT
    source_system,
    external_order_id,
    customer_ref,
    order_total,
    order_state,
    source_revision
FROM demo_orders_269
ORDER BY source_system, external_order_id;
```

State after Batch 1 → Batch 1 replay → Batch 2 → Batch 2 replay → Batch 3:

| Source | Order ID | Customer | Total | Status | Revision |
|---|---|---|---:|---|---:|
| POS | ORD-1001 | C-09 | 190 | refunded | 2 |
| WEB | ORD-1001 | C-01 | 125 | paid | 2 |
| WEB | ORD-1002 | C-02 | 80 | pending | 1 |
| WEB | ORD-1003 | C-03 | 50 | paid | 1 |
| WEB | ORD-1004 | C-04 | 75 | pending | 1 |

Row count is **5**, and distinct business key count is **5**. No duplicates came from replays, and stale data did not clobber newer revisions.

Once finished with the lab, clean up the prepared statement:

```sql
DEALLOCATE load_demo_batch_269;
```

## 11. Version Update Rules and Their Limitations

The condition:

```sql
WHERE EXCLUDED.source_revision > t.source_revision
```

means **accept strictly newer source versions only**. It brings four important properties:

1. Replays of the same revision are skipped.
2. Stale older versions arriving late cannot overwrite newer state.
3. Newer revisions are recorded even when business attributes stayed identical.
4. Same-revision rows with differing payloads are **also skipped**—which is why conflict detection must happen upfront rather than assuming a skipped update means clean input.

### 11.1. Why Still Update source_revision If Payload Values Didn't Change?

Suppose revision 2 keeps `order_total = 120` and `order_state = 'paid'` unchanged from revision 1. If we skipped updating just because business fields matched, the target would remain stuck at revision 1.

Later, another revision 1 event—or a lower-revision update with different data—might arrive out of order; missing the higher stored revision number would break version comparisons.

Thus, when sources provide reliable revisions, **the revision itself is part of the synchronized state**, even when visible attributes stay unchanged. Decide explicitly whether `updated_at` should change on revision-only bumps.

### 11.2. What If the Source Only Provides a Change Timestamp?

A conditional guard like:

```sql
WHERE EXCLUDED.source_changed_at > t.source_changed_at
```

works when the source guarantees **strictly monotonic timestamps with sufficient resolution** per key.

Yet timestamps can tie, clocks can skew, events can replay, and time zones can be recorded inconsistently. Without ordering guarantees, “largest timestamp” may still pick the wrong update.

A strong source contract provides `revision`, `sequence_number`, or ordered `event_id`s rather than asking the database to infer recency from wall clocks.

### 11.3. Never Compare Target updated_at Against Source Timestamps

Target `updated_at` reflects database processing time. It can be newer than `source_changed_at` of a valid delayed event, or older than a skewed source clock.

Keep these fields distinct:

| Field | Meaning |
|---|---|
| `source_revision` | Version issued by the source system |
| `source_changed_at` | Time the entity changed in the source |
| `received_at` | Time the pipeline received the message |
| `created_at` | Time the target row was created |
| `updated_at` | Time the target row was updated |

Never mix these fields interchangeably without an explicit business rule.

## 12. Choosing Between DO NOTHING and DO UPDATE

These two conflict policies are not equivalent.

### 12.1. Insert-If-Absent

```sql
INSERT INTO demo_orders_269 (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1003', 'C-03',
    999.00, 'paid', 99, TIMESTAMPTZ '2025-07-01 00:00:00+00'
)
ON CONFLICT (source_system, external_order_id)
DO NOTHING;
```

`WEB/ORD-1003` already exists, so its total **does not change to 999**. This fits **immutable entities** or contracts where all duplicate deliveries of an existing key must be ignored.

If orders can legitimately change after creation, `DO NOTHING` causes **lost updates**.

### 12.2. Version-Guarded Upsert

`DO UPDATE` fits tables storing **current entity state**. Always specify update conditions: revision, valid state transitions, authorized source, etc.

An unconditional update:

```sql
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    order_total = EXCLUDED.order_total,
    updated_at = CURRENT_TIMESTAMP
```

causes **reloading the exact same record** to bump `updated_at` and fire triggers/CDC even when nothing changed. That is why our lesson uses `WHERE EXCLUDED.source_revision > t.source_revision`.

### 12.3. Without Revisions, Updating Only When Data Differs

PostgreSQL provides `IS DISTINCT FROM` for `NULL`-safe comparison:

```sql
-- Illustrative pattern, assuming keys and write permissions are validated.
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    customer_ref = EXCLUDED.customer_ref,
    order_total = EXCLUDED.order_total,
    order_state = EXCLUDED.order_state,
    updated_at = CURRENT_TIMESTAMP
WHERE
    ROW(t.customer_ref, t.order_total, t.order_state)
    IS DISTINCT FROM
    ROW(EXCLUDED.customer_ref, EXCLUDED.order_total, EXCLUDED.order_state)
```

This suppresses no-op updates when payloads match, yet **does not protect against stale late-arriving data**: a differing old payload can still overwrite newer data. It detects **payload differences**, not **version order**.

## 13. NULLs in UNIQUE Keys: A Frequently Missed Trap

In PostgreSQL, a standard `UNIQUE` constraint permits **multiple rows holding `NULL`** in key columns, because `NULL`s are not treated as equal by default unique indexes.

Conceptual example:

```sql
CREATE TEMP TABLE demo_optional_ref_269 (
    tenant_id INTEGER NOT NULL,
    external_ref TEXT,
    UNIQUE (tenant_id, external_ref)
);

INSERT INTO demo_optional_ref_269 VALUES
    (1, NULL),
    (1, NULL);
```

Under PostgreSQL's default unique semantics, both rows with `external_ref = NULL` are accepted. Whenever a column is a **mandatory component of the business key**, declare it `NOT NULL`.

### 13.1. Mandatory Key: NOT NULL and UNIQUE

```sql
CREATE TEMP TABLE demo_strict_ref_269 (
    tenant_id INTEGER NOT NULL,
    external_ref TEXT NOT NULL,
    payload TEXT,
    UNIQUE (tenant_id, external_ref)
);
```

Now missing `external_ref` is rejected, and two rows sharing `(tenant_id, external_ref)` are rejected too.

### 13.2. When NULL Should Count as a Duplicate

PostgreSQL 15+ supports:

```sql
-- PostgreSQL 15+, use only when business rules genuinely require it.
CREATE TEMP TABLE demo_nulls_not_distinct_269 (
    tenant_id INTEGER NOT NULL,
    external_ref TEXT,
    UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)
);
```

Here two rows `(tenant_id = 1, external_ref = NULL)` conflict with each other.

Still, this is not a substitute for missing business keys. If many distinct records lack an upstream identifier, forcing all `NULL`s into “the same entity” is also wrong. Standard policy is to **reject or quarantine keyless inputs**.

## 14. Normalizing Business Keys Before Uniqueness Checks

These strings may represent the same code under one source's contract:

```text
" ord-1001 "
"ORD-1001"
"Ord-1001"
```

Yet other systems treat case or whitespace as significant. Always normalize according to the **identity contract**, not guesswork.

### 14.1. Purposeful Normalization Example

Suppose `WEB` defines order IDs as case-insensitive and trimmed of surrounding spaces. You can normalize via:

```sql
UPPER(BTRIM(external_order_id))
```

into a generated `external_order_id_norm` column guarded by `UNIQUE`.

Clean design:

```sql
CREATE TEMP TABLE demo_normalized_keys_269 (
    tenant_id INTEGER NOT NULL,
    external_order_id_raw TEXT NOT NULL,
    external_order_id_norm TEXT GENERATED ALWAYS AS (
        UPPER(BTRIM(external_order_id_raw))
    ) STORED,
    CHECK (BTRIM(external_order_id_raw) <> ''),
    UNIQUE (tenant_id, external_order_id_norm)
);
```

With this setup, `' ord-1001 '` and `'ORD-1001'` for the same tenant collide cleanly.

### 14.2. Questions to Settle Before Normalizing

- Does the source genuinely treat `abc` and `ABC` as identical?
- May hyphens, inner spaces, or leading zeros be stripped?
- Are `"0012"` and `"12"` two distinct codes?
- Do Unicode diacritics or collation rules affect comparisons?
- Should both **raw key** and **canonical key** be retained for source troubleshooting?

**Over-normalizing merges two real entities into one**, which is just as dangerous as under-normalizing and creating duplicates.

## 15. Multi-Column UNIQUE Keys in Multi-Tenant Systems

Suppose each tenant independently assigns `C-001` to its own customer:

```sql
CREATE TEMP TABLE demo_tenant_customers_269 (
    customer_pk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    external_customer_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    UNIQUE (tenant_id, external_customer_id)
);
```

Insert two customers:

```sql
INSERT INTO demo_tenant_customers_269 (
    tenant_id, external_customer_id, full_name
)
VALUES
    (10, 'C-001', 'An'),
    (20, 'C-001', 'Binh');
```

Both rows are valid because they belong to different tenants.

Using `UNIQUE(external_customer_id)` alone would falsely collide two different tenants' customers. Having no unique constraint allows two sessions to insert duplicate `C-001` **inside the same tenant**.

In multi-tenant pipelines, every lookup, deduplication partition, and conflict target must include the **full scope key**:

```sql
ON CONFLICT (tenant_id, external_customer_id)
DO UPDATE SET
    full_name = EXCLUDED.full_name
```

Enforce tenant access control in both application and database layers as well; unique keys enforce uniqueness, **never authorization**.

## 16. Changing or Reused Business Keys

Good keys are stable, yet real life brings exceptions:

- A source system changes its order ID format.
- A company merges two systems, altering ID scopes.
- External IDs get recycled after several years.
- Customer profiles are merged or split.
- A record is soft-deleted and recreated with the same code.

### 16.1. Never Treat a Key Rename Automatically as a New Order

If the same entity renames from `OLD-1001` to `NEW-1001`, upserting on the new key inserts a **second row**. `UNIQUE` cannot know both codes belong to one entity.

You may need an **identity mapping table**:

```text
(source_system, external_id) → canonical_entity_id
```

When the source emits a key-rename event, update the mapping per business rules. Never delete old records or merge rows purely based on matching names, emails, or totals.

### 16.2. When Sources Recycle IDs

If `ORD-1001` can be reused for a brand-new order in a future period, `(source_system, external_order_id)` is no longer unique across time.

Add a source-defined discriminator such as `source_epoch`, `document_type`, or namespace **only if it genuinely forms part of entity identity**. Never tack on `load_date` blindly, as that turns every reload on another day into a new entity.

## 17. Soft Deletes and Uniqueness on Active Records Only

Suppose a tenant may have only one **active** contact code while preserving soft-deleted rows for auditing.

PostgreSQL offers **partial unique indexes**:

```sql
CREATE TEMP TABLE demo_soft_deleted_269 (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    external_contact_id TEXT NOT NULL,
    label TEXT NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_demo_active_contact_269
ON demo_soft_deleted_269 (tenant_id, external_contact_id)
WHERE deleted_at IS NULL;
```

This index enforces uniqueness **strictly among rows where `deleted_at IS NULL`**. Soft-deleted rows may share keys with active rows per policy.

### 17.1. Upserting Against a Partial Unique Index

With PostgreSQL `ON CONFLICT`, repeat the matching index predicate:

```sql
INSERT INTO demo_soft_deleted_269 AS c (
    tenant_id, external_contact_id, label, deleted_at
)
VALUES (10, 'P-001', 'Main contact', NULL)
ON CONFLICT (tenant_id, external_contact_id)
WHERE deleted_at IS NULL
DO UPDATE SET
    label = EXCLUDED.label;
```

**Do not assume** `ON CONFLICT ON CONSTRAINT ...` can target a partial unique index: a partial unique index is an **index**, not a table-wide `UNIQUE CONSTRAINT`.

### 17.2. Reactivating vs. Creating New Lifecycles

If a soft-deleted contact arrives again, creating a fresh row may be right or wrong depending on domain policy. Some systems **restore the existing row** to preserve ID continuity; others start a **new lifecycle**.

Choose based on business rules—never pick `ON CONFLICT DO NOTHING` vs. `DO UPDATE` merely from seeing a `deleted_at` column.

## 18. Transactions: Multi-Table Loads Must Stay Consistent

An order has parent `orders` and child `order_items`. Updating the parent while failing on line items leaves inconsistent state.

In PostgreSQL:

```sql
BEGIN;

-- Step 1: validate batch data and resolve business keys.
-- Step 2: UPSERT orders table.
-- Step 3: UPSERT/replace line items by line business key.
-- Step 4: record batch processing status.

COMMIT;
```

If any step fails and everything must roll back:

```sql
ROLLBACK;
```

This is a **workflow outline**, not an executable script since line/log tables are omitted. Put mutually dependent changes inside **one transaction** whenever possible.

### 18.1. Do Not Equate Row Counts with Source Entity Counts

A batch might break down as:

```text
100 source rows
→ 96 distinct keys after deduplication
→ 5 new keys inserted
→ 12 keys updated to newer revision
→ 79 keys left unchanged
```

Reporting the `INSERT` row count as “processed 100 records” misleads operators. Track separately:

- Raw source rows received.
- Valid business keys.
- Source duplicates collapsed.
- New keys inserted.
- Existing keys updated.
- Duplicate/stale rows skipped.
- Rows quarantined for errors.

In Section 10's query, `RETURNING` emits both inserted and updated rows **without distinguishing them in those selected columns**. If operations need exact insert-vs-update splits, design explicit auditing or detection rather than guessing from surrogate IDs.

### 18.2. Commit Before Acknowledging Messages

Suppose a consumer reads from a queue:

```text
Receive event → write DB → COMMIT → acknowledge message to queue
```

If the consumer crashes after `COMMIT` and before acknowledging, the queue redelivers the event. Idempotent database design ensures the replay creates no duplicates.

If you acknowledge the queue **before the database commits**, a subsequent DB error drops the event while the queue considers it done. Order acknowledgments and retries carefully around your message broker.

### 18.3. Transactions Do Not Automatically Span External APIs

A standard DB transaction cannot wrap emails, payment gateways, or HTTP APIs. To update the DB and emit reliable downstream messages together, use a **transactional outbox**: write domain changes and an outbox row in the same transaction, then let a separate worker dispatch with idempotent delivery.

## 19. Batch Logs and Preventing Re-Processing of the Same Batch

Beyond entity-level uniqueness, track **import batches**:

```sql
CREATE TEMP TABLE demo_batch_log_269 (
    batch_id INTEGER PRIMARY KEY,
    source_name TEXT NOT NULL,
    content_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('started', 'completed', 'failed')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);
```

Meaning:

- `batch_id`: identifies the processing run.
- `content_fingerprint`: hash/fingerprint catching the same batch ID arriving with altered content.
- `status`: execution state.
- `completed_at`: completion timestamp.

### 19.1. Batch-Level Uniqueness and Entity-Level Uniqueness Are Distinct Layers

| Layer | Key | Goal |
|---|---|---|
| Batch log table | `batch_id` or `(source_name, batch_external_id)` | Identify already-processed batches |
| Orders table | `(source_system, external_order_id)` | One row per business order |
| Events table | `(source_system, event_id)` | Identify each event to avoid double-processing |
| Order lines table | `(source_system, external_order_id, line_id)` | Prevent duplicate lines inside an order |

A new batch can still carry orders seen in an earlier batch, so batch logging **never replaces** entity-level `UNIQUE` keys on target tables.

### 19.2. What If an Old batch_id Arrives with Different Content?

Never mark it “already done” and skip blindly. Upstream might have accidentally reused a batch ID for a different file.

Compare fingerprints and metadata:

- Same ID, same fingerprint, `completed` → confirm already processed.
- Same ID, different fingerprint → flag conflict / quarantine.
- Incomplete prior run → decide retry/resume or rollback.
- Connection lost on commit → verify committed state before retrying.

Compute content fingerprints from a **canonical deterministic representation**, avoiding false mismatches from line endings or irrelevant column order—while ensuring fingerprints remain collision-resistant.

## 20. Deletion Rules: Snapshots, Deltas, and Tombstones

Not every feed delivers changes with per-entity `revision` numbers.

### 20.1. Delta / Event Feeds

Source sends:

```text
ORD-1001 revision 2 → total 125
```

Current-state tables handle this with revision-guarded upserts. To preserve **event history**, append to an event table keyed by `event_id` rather than overwriting current state alone.

### 20.2. Full Snapshots

Source sends a file containing **all active orders in a scope**. Target rows absent from a new snapshot might need to be **marked inactive**—but only once the snapshot is verified **complete and successful**.

Never blindly run:

```sql
-- DANGEROUS: do not use when the batch is only a partial delta.
DELETE FROM target
WHERE business_key NOT IN (SELECT business_key FROM staging);
```

If staging holds only a partial update or contains `NULL`, that query wipes valid data.

For full-snapshot syncs, enforce snapshot scope (tenant, date, source), completeness checks, locking, concurrency control, and soft-delete rules. Apply “absent from snapshot” strictly **within the verified snapshot scope**.

### 20.3. Tombstones: Delete Events with Identity and Version

A source might send:

```text
key = WEB / ORD-1001
revision = 4
operation = delete
```

If you physically delete the target row, a late revision 2 event arriving later could resurrect the deleted order because the key is gone.

To prevent **zombie resurrections**, systems store a **tombstone** or `deleted` state alongside the highest seen revision. When stale events arrive, the revision guard protects the deleted state.

How long to retain tombstones depends on event retention windows and late-arrival SLAs. Never assume physical `DELETE` is right for every pipeline.

## 21. Subtle Side Effects of Upserts

A reload might create zero business duplicates yet still leave side effects.

### 21.1. Identity Sequences Can Still Develop Gaps

When an insert hits a conflict, engines often allocate the identity/sequence number before resolving the conflict. Consequently, `order_pk` can show gaps even with only five orders stored.

**Never use contiguous auto-increment IDs to verify idempotent reloads.** Verify business keys, row counts, and revision numbers instead.

### 21.2. Triggers and updated_at

An unguarded `ON CONFLICT DO UPDATE` runs an `UPDATE` even when values are identical, which:

- Advances `updated_at`.
- Fires update and audit triggers.
- Generates dead tuples, WAL/binlog entries, and CDC traffic.
- Triggers external notifications if triggers aren't guarded.

Adding `WHERE` to the update branch cuts out redundant writes. Still, the initial insert attempt and trigger behavior depend on DBMS mechanics; never assume empty `RETURNING` means zero internal engine work occurred.

### 21.3. Nondeterministic Values During Loads

Assignments like:

```sql
updated_at = CURRENT_TIMESTAMP
```

or generating fresh random codes on every receipt cause state to drift across replays if the update branch fires unnecessarily.

Principle: fields representing **source facts** should come deterministically from the source or be generated **only upon initial creation**; processing timestamps need clear replay rules.

## 22. Concurrency, Isolation Levels, and Contention

A unique constraint guarantees **at the database level** that no two active rows share the same valid key. It does not automatically serialize all higher-level business workflows.

Suppose two workers concurrently process updates for `WEB/ORD-1001`:

```text
Worker A: revision 3
Worker B: revision 4
```

With `ON CONFLICT DO UPDATE ... WHERE EXCLUDED.source_revision > t.source_revision`, PostgreSQL serializes conflicting updates on that target row using row locks. Provided updates are guarded properly, revision 3 cannot overwrite revision 4.

Still account for:

- Transaction isolation levels and retries on serialization failures/deadlocks.
- Whether revisions strictly increase monotonically per **exact key**.
- Same-revision payloads that disagree.
- Allowed state transitions (e.g., `refunded` followed by `pending`).
- Multi-table and external-system coordination.

`UNIQUE` stops **duplicate identities**, not every multi-step workflow race condition.

### 22.1. Retry Whole Transactions

If the DB raises a retryable error such as deadlock or serialization failure, retry the **entire transaction** with bounded attempts and backoff.

Retries must be safe even if the prior attempt actually committed before the connection dropped—which is precisely why idempotent reloading and keyed batch/event tracking exist.

### 22.2. Multi-Key Contention

A batch may touch hundreds of keys; two concurrent batches processing overlapping keys in different orders are far more likely to block or deadlock than single-row writes.

Consider deterministic key ordering, smaller batch sizes, partitioned worker queues, or serialized locking per scope. Base tuning on real workload contention and isolation levels—never replace database `UNIQUE` constraints with in-memory application locks not shared across all writers.

## 23. Post-Load Reconciliation

After loading, run reconciliation queries to confirm the pipeline produced the expected state. These queries are **read-only** against Section 10's loaded sample table.

### 23.1. Target Row Count

```sql
SELECT COUNT(*) AS target_rows
FROM demo_orders_269;
```

After Batch 1 and Batch 2: **5** rows.

### 23.2. Count Distinct Business Keys

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT (source_system, external_order_id)) AS distinct_business_keys
FROM demo_orders_269;
```

Result: **5** and **5**.

With `NOT NULL` and `UNIQUE` on the business key, both counts must match. This is a readable sanity check, **never a replacement** for the unique constraint—a query sees one instant, while the constraint protects every write continuously.

### 23.3. Inspect Staging Duplicates

```sql
SELECT
    batch_id,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT (source_system, external_order_id))
        AS distinct_business_keys
FROM demo_stage_orders_269
GROUP BY batch_id
ORDER BY batch_id;
```

Result:

| Batch | Source Rows | Distinct Business Keys |
|---:|---:|---:|
| 1 | 4 | 4 |
| 2 | 5 | 4 |
| 3 | 1 | 1 |

Batch 2 has **one intra-batch duplicate** by business key. Classify duplicates as in Section 8 before discarding them, since they could be multiple revisions or conflicting payloads.

### 23.4. Find Late-Arriving Inputs Compared to Target State

```sql
SELECT
    s.batch_id,
    s.source_row_no,
    s.source_system,
    s.external_order_id,
    s.source_revision AS incoming_revision,
    t.source_revision AS stored_revision
FROM demo_stage_orders_269 AS s
JOIN demo_orders_269 AS t
    ON t.source_system = s.source_system
   AND t.external_order_id = s.external_order_id
WHERE s.source_revision < t.source_revision
ORDER BY s.batch_id, s.source_row_no;
```

For example, revision 1 of `WEB/ORD-1001` in Batch 3 shows up because the target holds revision 2. Earlier rows from Batch 1 also show up once Batch 2 has advanced their revisions.

### 23.5. Find Same-Revision Payload Mismatches

```sql
SELECT
    s.batch_id,
    s.source_row_no,
    s.source_system,
    s.external_order_id,
    s.source_revision
FROM demo_stage_orders_269 AS s
JOIN demo_orders_269 AS t
    ON t.source_system = s.source_system
   AND t.external_order_id = s.external_order_id
WHERE s.source_revision = t.source_revision
  AND ROW(
      s.customer_ref, s.order_total, s.order_state, s.source_changed_at
  ) IS DISTINCT FROM ROW(
      t.customer_ref, t.order_total, t.order_state, t.source_changed_at
  )
ORDER BY s.batch_id, s.source_row_no;
```

Against our sample data after loading, this returns **0 rows**. Any match is a critical alert: same identity and version, yet differing state. Route anomalies to an alert/quarantine channel instead of ignoring them silently.

### 23.6. Reconciliation Should Separate Source Rows from State Changes

Batch 2 example:

```text
Source rows received:               5
Distinct keys after dedup:          4
New keys inserted:                  1
Keys updated to newer revision:     2
Same-revision keys left unchanged:  1
Total target rows after batch:      5
```

These metrics distinguish “pipeline safely skipped a replay” from “pipeline silently dropped real updates.”

## 24. Reloading Across DBMSs: Similarities and Differences

Every major relational DBMS enforces unique keys, yet upsert syntax and conflict mechanics differ.

### 24.1. PostgreSQL: ON CONFLICT

```sql
INSERT INTO orders AS t (
    source_system, external_order_id,
    amount, source_revision
)
VALUES ('WEB', 'ORD-1001', 125, 2)
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    amount = EXCLUDED.amount,
    source_revision = EXCLUDED.source_revision
WHERE EXCLUDED.source_revision > t.source_revision;
```

This **structural** example assumes matching columns on `orders`. PostgreSQL can target conflict keys by columns or by explicit unique constraint name where appropriate.

### 24.2. MySQL: ON DUPLICATE KEY UPDATE

Common MySQL pattern:

```sql
-- MySQL, structural example:
INSERT INTO orders (
    source_system, external_order_id, amount
)
VALUES ('WEB', 'ORD-1001', 125)
ON DUPLICATE KEY UPDATE
    amount = 125;
```

MySQL triggers `ON DUPLICATE KEY UPDATE` on any colliding primary/unique key, **without selecting a specific conflict target column list like PostgreSQL**.

If a table has **multiple unique constraints**, verify which key collided and which row gets updated—never let a secondary unique collision overwrite the wrong entity.

Syntax for referencing incoming values in the update clause varies across MySQL versions; legacy `VALUES(col)` has been deprecated/discouraged in recent releases. Check your exact MySQL version before translating PostgreSQL `EXCLUDED` queries.

### 24.3. SQLite: ON CONFLICT DO UPDATE

SQLite supports PostgreSQL-style upserts:

```sql
-- SQLite 3.24.0+; structural example:
INSERT INTO orders (
    source_system, external_order_id, amount
)
VALUES ('WEB', 'ORD-1001', 125)
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET amount = excluded.amount;
```

Never confuse this with `INSERT OR REPLACE`: SQLite's replace mode can delete the old row and insert a new one, affecting foreign keys, triggers, and row metadata. It is not a controlled in-place update.

### 24.4. SQL Server: UNIQUE with UPDATE/INSERT or MERGE

SQL Server provides `MERGE`, yet concurrency, locking, and version quirks require careful design—never assume adding `MERGE` prevents all race conditions.

A transactional **update-if-present, else-insert** pattern:

```sql
-- SQL Server: outline only; requires proper locking and isolation design.
BEGIN TRANSACTION;

UPDATE dbo.orders
SET amount = @amount
WHERE source_system = @source_system
  AND external_order_id = @external_order_id;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.orders (
        source_system, external_order_id, amount
    )
    VALUES (
        @source_system, @external_order_id, @amount
    );
END;

COMMIT TRANSACTION;
```

**This alone is not race-proof.** Under concurrency, two sessions can still race between `UPDATE` and `INSERT`; keep `UNIQUE` in the database, apply range/row locks or proper isolation, and handle retries on key collisions. Extend with revision guards to block stale overwrites.

### 24.5. Oracle Database: MERGE

Oracle provides `MERGE INTO ... USING ... ON ... WHEN MATCHED ... WHEN NOT MATCHED ...`:

```sql
-- Oracle: structural example; does not run on PostgreSQL.
MERGE INTO orders t
USING (
    SELECT 'WEB' AS source_system,
           'ORD-1001' AS external_order_id,
           125 AS amount
    FROM dual
) s
ON (
    t.source_system = s.source_system
    AND t.external_order_id = s.external_order_id
)
WHEN MATCHED THEN
    UPDATE SET t.amount = s.amount
WHEN NOT MATCHED THEN
    INSERT (source_system, external_order_id, amount)
    VALUES (s.source_system, s.external_order_id, s.amount);
```

When `USING` supplies multiple rows for the same key, `MERGE` throws stability/determinism errors. Therefore, **source deduplication and `UNIQUE` constraints** remain essential regardless of whether the keyword is `MERGE` or `ON CONFLICT`.

### 24.6. Mechanism Selection Table

| DBMS | Constraint | Common Conflict-Aware Load Mechanism |
|---|---|---|
| PostgreSQL | `PRIMARY KEY` / `UNIQUE` / unique index | `INSERT ... ON CONFLICT DO NOTHING/DO UPDATE` |
| MySQL/InnoDB | `PRIMARY KEY` / `UNIQUE` | `INSERT ... ON DUPLICATE KEY UPDATE` |
| SQLite | `PRIMARY KEY` / `UNIQUE` | `INSERT ... ON CONFLICT ... DO UPDATE` |
| SQL Server | `PRIMARY KEY` / `UNIQUE` | Transactional `UPDATE`/`INSERT` or concurrency-hardened `MERGE` |
| Oracle | `PRIMARY KEY` / `UNIQUE` | `MERGE` or conflict-aware upsert strategy |

Regardless of syntax, three questions stay constant: **what is the identity**, **where is uniqueness enforced**, and **when a new record arrives, who is authorized to overwrite existing state**?

## 25. Unique Keys and Partitioned Tables

When a target table is partitioned by time or tenant, **global** unique constraints may be restricted by partitioning rules and DBMS version.

For instance, if the business key is `(source_system, external_order_id)` yet the table is partitioned by `load_date`, defining `UNIQUE(source_system, external_order_id, load_date)` allows **the same order to appear across multiple load dates**:

```text
WEB / ORD-1001 / load_date=01/06
WEB / ORD-1001 / load_date=02/06
```

Rows in different partitions do not collide if uniqueness includes the partition key—breaking the “one row per order” invariant.

In PostgreSQL, unique constraints on partitioned tables must include all partition key columns. If a business key lacks the partition key, reconsider partitioning strategy, maintain an unpartitioned key-index table, or separate current-state vs. history models.

**Never append `load_date` to a unique key just to satisfy DDL syntax** if doing so turns every reload on a new day into a duplicate entity.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only an identity primary key | Every reload creates a new ID for the same order | Enforce `UNIQUE` on the business key |
| Choosing too narrow a key | Valid orders from two sources collide | Include required namespace/source/tenant columns |
| Choosing too broad a key (adding `load_date`) | Same order reloaded tomorrow fails to collide | Keep true entity identity; separate batch metadata |
| Using `SELECT NOT EXISTS` without `UNIQUE` | Race conditions under concurrent writers | Enforce DB `UNIQUE` + upsert/retry |
| `ON CONFLICT DO NOTHING` for mutable entities | Drops newer revisions | Conditional `DO UPDATE` |
| Unconditional `DO UPDATE` | Replays bump timestamps and fire triggers/CDC | Guard by revision or payload diff |
| Picking the last staging row without checking | Masks same-revision payload conflicts | Validate conflicts before deduplicating |
| Passing duplicate source keys into one `DO UPDATE` | Error affecting the same target row twice | One valid row per key prior to upsert |
| Relying purely on arrival timestamps | Late older events overwrite newer state | Use monotonic source revisions/sequences |
| Ignoring same-revision payload mismatches | Silent data corruption | Quarantine / alert |
| Allowing `NULL` in business keys | Standard `UNIQUE` may allow duplicate `NULL`s | `NOT NULL` or explicit `NULL` rules |
| Normalizing IDs without a contract | Merges distinct entities | Approved canonicalization rules |
| Using `REPLACE` like an ordinary update | Deletes and re-inserts rows, breaking FKs/triggers | Use true upsert semantics |
| Assuming `MERGE` prevents all races | Concurrent writers still collide | `UNIQUE`, isolation levels, retries |
| Ignoring late-arriving older events | Newer state reverts backward | Update only when revision increases |
| Deleting rows without revision tracking | Late old events resurrect deleted entities | Tombstones or deletion guards |
| Expecting auto-increment IDs to be contiguous | Treats conflict-induced gaps as load failures | Verify business keys and revisions instead |
| Aggregating directly over staging | Duplicate deliveries get double-counted | Aggregate from target grain or deduplicated source |
| Not logging failed keys and batches | Hidden dropped rows | Batch audits, quarantine, reconciliation |
| Retries causing external side effects | Duplicate emails/payments | Idempotent side effects and outboxes |
| Enforcing uniqueness only per partition | Cross-partition entity duplicates | Design uniqueness across full business scope |

## 27. Practice Exercises with Solutions

Exercises 1–14 use `demo_orders_269` and `demo_stage_orders_269` from Sections 3–7 after executing Section 10's batches. Other hypothetical scenarios are labeled clearly.

### Exercise 1 — What Is the Order's Business Key?

Do these two rows collide?

```text
WEB / ORD-1001
POS / ORD-1001
```

**Solution:** No, because the business key is `(source_system, external_order_id)`. They share the external ID but originate from different source systems.

### Exercise 2 — Why Isn't a Unique `order_pk` Enough?

**Solution:** `order_pk` only distinguishes **physical rows**. One business order could still be reloaded into multiple rows with different `order_pk`s. `UNIQUE(source_system, external_order_id)` protects entity uniqueness.

### Exercise 3 — Staging Row Count in Batch 2

```sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(DISTINCT (source_system, external_order_id))
        AS business_keys
FROM demo_stage_orders_269
WHERE batch_id = 2;
```

**Solution:** `source_rows = 5`, `business_keys = 4`. Two rows share `WEB/ORD-1001` as intra-batch duplicates.

### Exercise 4 — Batch 1 Initial Load and Replay

After Batch 1 loads initially, how many orders exist? Does re-running `EXECUTE load_demo_batch_269(1)` add rows?

**Solution:** Initially **4 orders**. Replaying neither inserts nor updates because revisions match; still **4 orders**.

### Exercise 5 — How Many Changes Does Batch 2 Make?

**Solution:** **3 keys change**: `WEB/ORD-1001` updates, `POS/ORD-1001` updates, and `WEB/ORD-1004` inserts. `WEB/ORD-1002` has the same revision and stays untouched. Target holds **5 orders**.

### Exercise 6 — Does a Late Older Revision Apply?

`WEB/ORD-1001` is at revision 2, and a revision 1 event arrives with total 115.

**Solution:** No. `EXCLUDED.source_revision > t.source_revision` evaluates to false; target total 125 is preserved.

### Exercise 7 — Why Have Both UNIQUE and ON CONFLICT?

**Solution:** `UNIQUE` enforces correctness inside the database across all concurrent writers. `ON CONFLICT` specifies **how to react when that key collides** (skip or conditionally update).

### Exercise 8 — The NOT EXISTS Trap

Two sessions concurrently check that an order does not exist, then both insert. Does `WHERE NOT EXISTS` alone guarantee no duplicates?

**Solution:** No. Both can observe it absent simultaneously. You need `UNIQUE` plus conflict-aware writes.

### Exercise 9 — Same Revision, Differing Payload

Two rows both claim `WEB/ORD-1001` revision 2, one with total 125 and another with 135.

**Solution:** This is a **contradiction** under our revision model. Never arbitrarily pick the last row; alert/quarantine or resolve via an upstream-approved conflict policy.

### Exercise 10 — UNIQUE on a Nullable Column

In PostgreSQL with `UNIQUE(tenant_id, external_ref)`, if `external_ref` allows `NULL`, can two `(10, NULL)` rows coexist?

**Solution:** Yes under default unique semantics. For mandatory keys, declare `NOT NULL`; PostgreSQL 15+ adds `NULLS NOT DISTINCT` when `NULL` collisions are truly required.

### Exercise 11 — Verify Target Row Count

```sql
SELECT
    COUNT(*) AS rows_total,
    COUNT(DISTINCT (source_system, external_order_id))
        AS keys_total
FROM demo_orders_269;
```

**Solution:** After the sample loads, both counts equal **5**.

### Exercise 12 — Why Exclude load_date from the Order Key?

An order loads on June 1 and reloads on June 2. If the unique key is `(source_system, external_order_id, load_date)`, what happens?

**Solution:** Two loads on different dates produce distinct keys, storing **two rows for the same order**. `load_date` is batch metadata, not part of order identity.

### Exercise 13 — DO NOTHING vs. DO UPDATE

An order exists with total 120, and revision 2 arrives with total 125. If you run `DO NOTHING`, does the target reach the new state?

**Solution:** No. `DO NOTHING` leaves the old record untouched; if updates are expected, use version-guarded `DO UPDATE` with payload checks.

### Exercise 14 — Can Replays Increment order_pk?

Can identity/sequence values advance or develop gaps even when `ON CONFLICT` inserts no new row?

**Solution:** Yes. Sequence allocations do not roll back like contiguous counters. Never measure duplicate-order bugs by inspecting surrogate ID gaps.

### Exercise 15 — Key for a Payments Table

Order `ORD-1001` has two separate payments `PAY-1` and `PAY-2`. Should the payments table put `UNIQUE` on `order_id` alone?

**Solution:** No, because one order can have multiple payments. Key the table by unique payment identity, e.g., `(payment_provider, payment_id)` or a source-guaranteed transaction key.

### Exercise 16 — Why Doesn't Idempotent DB Replay Mean Exactly-Once Emails?

An order-creation event loads idempotently via `UNIQUE`, yet the app sends a confirmation email on every delivery.

**Solution:** The orders table stays duplicate-free, while emails still fire repeatedly. Side effects need their own idempotency tracking, such as an outbox or notification table keyed by action business key.

### Exercise 17 — Partial Snapshot Deletion Bug

A file contains only 20 new orders, yet the pipeline deletes every target order absent from the file. What goes wrong?

**Solution:** The file is a **delta**, not a full snapshot; treating absent keys as “deleted” wipes valid data. Only sync deletions against snapshots whose scope and completeness have been verified.

### Exercise 18 — SQL Guarding Against Non-Newer Revisions

Complete the PostgreSQL pattern:

```sql
INSERT INTO demo_orders_269 AS t (
    source_system, external_order_id, customer_ref,
    order_total, order_state, source_revision, source_changed_at
)
VALUES (
    'WEB', 'ORD-1001', 'C-01', 125, 'paid',
    2, TIMESTAMPTZ '2025-06-02 07:00:00+00'
)
ON CONFLICT (source_system, external_order_id)
DO UPDATE SET
    order_total = EXCLUDED.order_total,
    order_state = EXCLUDED.order_state,
    source_revision = EXCLUDED.source_revision,
    source_changed_at = EXCLUDED.source_changed_at
WHERE EXCLUDED.source_revision > t.source_revision;
```

**Solution:** The final `WHERE` updates only when the incoming revision exceeds the stored revision. With `WEB/ORD-1001` already at revision 2, this statement makes no change.

## 28. Step-by-Step Blueprint for Production Pipelines

Design a safe reloading pipeline in this order:

### Step 1: Define Grain and Business Key

State explicitly: “One target row represents **what entity**?” Does the key include tenant, source system, or document type? Can IDs change or be recycled?

### Step 2: Enforce Uniqueness in the Database

Define `UNIQUE` or `PRIMARY KEY` on the real business key, plus `NOT NULL` on mandatory components. Check `NULL` semantics, collation, normalization, soft deletes, and partitioning.

### Step 3: Classify Feed Type (Event, Delta, or Snapshot)

- **Event:** typically has an event ID and revision.
- **Delta:** carries changed records only.
- **Snapshot:** describes full state within a verified scope.

Feed type dictates how old versions, deletions, and omitted keys are handled.

### Step 4: Stage and Validate Inputs

Preserve batch/row lineage. Validate data types, missing keys, normalized keys, intra-batch duplicates, and same-revision payload mismatches. Quarantine invalid records rather than dropping silently.

### Step 5: Select One Valid Record per Key

For current-state tables, pick the highest verified source revision. For event tables, key by **event ID** to preserve all distinct events rather than collapsing to one state.

### Step 6: Execute Atomic Upsert

Pair DBMS upsert syntax with your unique constraint. Use `DO NOTHING` for immutable/first-write-wins data; `DO UPDATE` when newer versions apply. Block revision regressions.

### Step 7: Coordinate Transactions and Side Effects

Group mutually dependent writes in one transaction. Acknowledge queue messages only after commit; use outboxes or separate idempotency controls for external side effects.

### Step 8: Reconcile and Monitor

Log source row counts, valid keys, collapsed duplicates, inserts, updates, no-ops, stale skips, and errors. Reconcile target tables by business keys—never by contiguous identity numbers.

### Step 9: Test Edge Cases

Simulate at minimum:

- Initial batch load.
- Full batch replay.
- Intra-batch duplicate keys.
- Same external ID from two distinct sources.
- Newer revision update for an existing key.
- Late-arriving stale revision.
- Same revision with conflicting payload.
- Missing key components.
- Concurrent workers writing overlapping keys.
- Retry after server commit before client acknowledgment.
- Soft deletes/tombstones followed by late old events.
- Business key changes or partial snapshot feeds.

## 29. Summary

**The business key answers “which entity is this”; the `UNIQUE` constraint makes the database enforce that answer; the `UPSERT` policy decides what to do when the entity already exists.**

For safe reloading, never rely merely on `DISTINCT` over inputs or `NOT EXISTS` pre-checks. Define exact grain, keys, and uniqueness scope; enforce constraints inside the database; catch duplicates and conflicts in staging; use source versions to block stale overwrites; and decouple external side effects from target table uniqueness.

When all of these work together, re-running a batch becomes a **predictable, reconcilable operation** instead of a source of duplicate records, lost updates, or broken reports.

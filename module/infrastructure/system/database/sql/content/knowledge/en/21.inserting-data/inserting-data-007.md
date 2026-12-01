# Loading Data Through Staging Tables Before Confirmation

Loading data into a database is not always as simple as a single **INSERT INTO ... VALUES (...)** statement. In real applications, data arrives from CSV files, Excel spreadsheets, partner systems, event queues, or periodic sync jobs. Incoming rows may contain type mismatches, duplicate keys, missing lookup codes, extra whitespace, or changes not yet approved by a stakeholder. Writing directly into business tables risks creating bad records, modifying active products unexpectedly, or forcing manual cleanup.

**Loading via a staging table** is a query pattern that separates **receiving data** from **confirming/publishing data**:

1. Ingest raw source rows into a **staging table**.
2. Normalize and **validate data quality** without touching production business tables.
3. Classify accepted rows, rejected rows, and rejection reasons.
4. Allow the system or an authorized reviewer to **preview and approve** according to policy.
5. Only after approval, **INSERT/UPSERT into target tables inside a transaction**.
6. Record batch metadata, outcomes, and errors for auditing or controlled retries.

This lesson belongs to the **Inserting Data** chapter of the **Database SQL** module. Main examples use **PostgreSQL 15+** with self-contained temporary tables so you can practice safely without altering real business data. Later sections cover persistent staging tables, CSV loading, batch retries, multi-worker concurrency, and dialect differences.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the distinct roles of a **raw staging table**, **normalized/validated review table**, **target table**, and **import log**.
- Design a **batch_id + row_no** key to trace every line of an import run.
- Read raw source fields as `TEXT` before **CASTing to target types**, preventing one bad cell from aborting file ingestion.
- Validate required fields, value ranges, numeric formats, reference keys, and duplicate keys prior to publishing.
- Distinguish an **all-or-nothing** policy from **partial acceptance with error quarantine**.
- Use **INSERT ... SELECT**, **ON CONFLICT**, and **BEGIN/COMMIT/ROLLBACK** to publish data safely.
- Understand why **business approval** and **transaction COMMIT** are two separate decisions.
- Design batch retries to avoid unintended side effects and handle target data conflicts.
- Recognize the limits of session-scoped temporary staging, stale validations, concurrency locking, and large-file performance.

## 2. Three Distinct States: Staged, Approved, and Published

Consider a product catalog update file. Operations sends 10 rows: 3 rows meet all criteria, while 7 rows have issues such as duplicate SKUs, invalid prices, or non-existent categories.

If you import directly into **products**, you run into problems like:

- A bad row violates a `CHECK` or `FOREIGN KEY`, causing the entire `INSERT` to fail.
- Casting `'abc'` to `NUMERIC` aborts before listing all problematic rows.
- A repeated SKU in the same file causes `UPSERT` to update unpredictably or throw an error.
- Business reviewers never get a chance to compare proposed changes against active catalog data.
- It is unclear which rows were applied and which were skipped during manual recovery.

A staging design separates three milestones:

| Milestone | Where Does the Data Live? | What Has Been Confirmed? |
| --- | --- | --- |
| **Staged** | Staging table | The system captured the source record; **not yet certified valid** |
| **Reviewed / Approved** | Review results and batch status | Decided which rows qualify and are authorized to apply |
| **Published / Committed** | Target business table | Target write transaction has `COMMIT`ted successfully |

Key distinction:

- **Approval** is a business or operational governance decision: are these changes allowed to take effect?
- **COMMIT** is a DBMS action confirming changes inside a **database transaction**.
- A batch can be business-approved yet not written to target tables yet.
- A write statement can `COMMIT` even without human approval if the application omits the governance gate.

**Good staging design is not just adding another table; it is drawing a firm boundary between untrusted input and production-ready business data.**

## 3. Overall Flow of an Import Batch

~~~text
CSV / API / Partner System
             |
             v
    [1] RAW STAGING
    batch_id + row_no
    preserve original values
             |
             v
    [2] NORMALIZE
    trim, normalize codes,
    conditional formatting
             |
             v
    [3] VALIDATE
    required / type / range
    FK / duplicate / business rule
             |
       +-----+------+
       |            |
       v            v
  VALID ROWS     REJECTED ROWS
       |         + reason code
       |            |
       +-----+------+----> [4] PREVIEW / APPROVAL
                                |
                                v
                        [5] TRANSACTION
                        BEGIN
                        lock batch
                        record rejects
                        INSERT / UPSERT valid
                        set status PUBLISHED
                        COMMIT
                                |
                +---------------+--------------+
                |                              |
                v                              v
          target table                   audit / report
~~~

Some systems **reject the entire batch on any error**; others **accept valid rows only**. Both work well with staging, provided the policy is chosen upfront and reflected in batch statuses and outcome reports.

## 4. Practice Dataset: Importing a Product Catalog

We create:

- **demo_categories:** recognized product categories.
- **demo_products:** official target products table.
- **demo_import_batches:** status of each import run.
- **demo_product_stage:** raw rows from the file, intentionally storing unvalidated fields as `TEXT`.
- **demo_product_rejections:** unapplied rows and error codes.

All tables are **TEMP TABLEs** for this practice session. In production, staging and audit tables must persist across sessions whenever review/approval spans hours or involves different users.

### 4.1. Create Categories and Target Products Table

~~~sql
CREATE TEMP TABLE demo_categories (
    category_code TEXT PRIMARY KEY,
    category_name TEXT NOT NULL
);

INSERT INTO demo_categories(category_code, category_name)
VALUES
    ('VPP', 'Office Supplies'),
    ('DT',  'Electronics');

CREATE TEMP TABLE demo_products (
    sku            TEXT PRIMARY KEY,
    product_name   TEXT NOT NULL,
    category_code  TEXT NOT NULL
        REFERENCES demo_categories(category_code),
    unit_price_vnd NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_vnd > 0),
    active_flag    BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (sku = UPPER(BTRIM(sku))),
    CHECK (LENGTH(sku) BETWEEN 1 AND 30),
    CHECK (LENGTH(BTRIM(product_name)) BETWEEN 1 AND 120)
);

-- This product already exists to illustrate controlled updates.
INSERT INTO demo_products
    (sku, product_name, category_code, unit_price_vnd, active_flag)
VALUES
    ('P-107', 'Old Charger', 'DT', 160000, TRUE);
~~~

The target table holds final safeguards:

- **PRIMARY KEY(sku)** prevents multiple rows sharing an SKU.
- **FOREIGN KEY(category_code)** prevents products referencing non-existent categories.
- **CHECK(unit_price_vnd > 0)** prevents non-positive prices.
- **NOT NULL** prevents missing required fields at the storage level.
- **CHECK** rules on SKU format and name length enforce baseline conventions.

These constraints **do not replace staging**. They act as the **last line of defense** if earlier checks or data pipelines have bugs.

### 4.2. Create Batches, Staging, and Rejections Tables

~~~sql
CREATE TEMP TABLE demo_import_batches (
    batch_id        TEXT PRIMARY KEY,
    source_filename TEXT NOT NULL,
    import_policy   TEXT NOT NULL
        CHECK (import_policy IN ('STRICT', 'PARTIAL')),
    status          TEXT NOT NULL
        CHECK (status IN ('STAGED', 'APPROVED', 'PUBLISHED', 'CANCELLED')),
    expected_rows   INTEGER NOT NULL CHECK (expected_rows >= 0),
    received_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    approved_at     TIMESTAMPTZ,
    published_at    TIMESTAMPTZ
);

CREATE TEMP TABLE demo_product_stage (
    batch_id          TEXT NOT NULL
        REFERENCES demo_import_batches(batch_id),
    row_no            INTEGER NOT NULL CHECK (row_no > 0),
    raw_sku           TEXT,
    raw_product_name  TEXT,
    raw_category_code TEXT,
    raw_unit_price    TEXT,
    raw_active        TEXT,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id, row_no)
);

CREATE TEMP TABLE demo_product_rejections (
    batch_id    TEXT NOT NULL
        REFERENCES demo_import_batches(batch_id),
    row_no      INTEGER NOT NULL,
    error_code  TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id, row_no)
);

INSERT INTO demo_import_batches
    (batch_id, source_filename, import_policy, status, expected_rows)
VALUES
    ('CAT-2026-09-A', 'catalog-2026-09.csv', 'PARTIAL', 'STAGED', 10);
~~~

Together, **batch_id, row_no** uniquely identify a line within an import source: `row_no = 1` in batch A is **not** `row_no = 1` in batch B. The staging table intentionally omits business constraints like `NUMERIC` prices or foreign keys to `demo_categories`, because its job is to **capture and inspect raw input**, even when invalid.

**Note:** using `TEXT` in raw staging does not guarantee every file loads cleanly. Severely malformed CSVs, broken delimiters, or mismatched column counts can still fail during file parsing. `TEXT` staging mainly ensures **cell-content errors** like `'abc'` in a price field are captured for classification.

### 4.3. Load 10 Raw Rows from a Simulated File

To avoid external files in this practice session, we use `INSERT` to simulate rows parsed from CSV:

~~~sql
INSERT INTO demo_product_stage
    (batch_id, row_no, raw_sku, raw_product_name,
     raw_category_code, raw_unit_price, raw_active)
VALUES
    ('CAT-2026-09-A',  1, ' p-100 ', 'Notebook',      'vpp',  '120000',  'yes'),
    ('CAT-2026-09-A',  2, 'P-101',   'Mouse',         'DT',   '250000',  'true'),
    ('CAT-2026-09-A',  3, 'P-102',   'USB 64GB',      'dt',   '90000',   '1'),
    ('CAT-2026-09-A',  4, ' p-101 ', 'Gaming Mouse',  'DT',   '270000',  'true'),
    ('CAT-2026-09-A',  5, 'P-103',   'Book',          'SACH', '45000',   'yes'),
    ('CAT-2026-09-A',  6, 'P-104',   'Speaker',       'DT',   'abc',     'true'),
    ('CAT-2026-09-A',  7, '   ',     'Ballpoint Pen', 'VPP',  '85000',   'yes'),
    ('CAT-2026-09-A',  8, 'P-105',   'Label',         'VPP',  '0',       'yes'),
    ('CAT-2026-09-A',  9, 'P-106',   'Whiteboard',    'VPP',  '350000',  'maybe'),
    ('CAT-2026-09-A', 10, 'P-107',   'USB-C Charger', 'DT',   '180000',  'false');
~~~

Quick breakdown of the rows:

| row_no | Scenario | Action Needed |
| ---: | --- | --- |
| 1 | SKU has whitespace, lowercase; category `vpp` | Normalize to **P-100 / VPP** |
| 2 and 4 | Two rows share the same SKU after normalization | Detect **intra-batch duplicate key** |
| 3 | Valid price, `active = 1`, category `dt` | Valid conversion |
| 5 | Category `SACH` not in catalog | Reject for **non-existent reference** |
| 6 | Price `'abc'` | Reject for **non-numeric value** |
| 7 | SKU is whitespace-only | Reject for **missing key** |
| 8 | Price equals 0 | Reject for **domain range violation** |
| 9 | Active = `'maybe'` | Reject for **invalid boolean** |
| 10 | SKU `P-107` already exists in target table | **Update** if approved |

Expected counts: **10 raw rows, 3 valid rows, 7 rejected rows**. The example policy is **PARTIAL**: after review, we can publish the 3 valid rows and record rejection reasons for the remaining 7.

## 5. Reading Raw Data Without Casting Yet

Before confirmation, operators need to inspect the **exact source values**:

~~~sql
SELECT
    row_no,
    raw_sku,
    raw_product_name,
    raw_category_code,
    raw_unit_price,
    raw_active
FROM demo_product_stage
WHERE batch_id = 'CAT-2026-09-A'
ORDER BY row_no;
~~~

**Do not rush into `CAST(raw_unit_price AS NUMERIC)`** in this query: row 6 has `'abc'`, which would crash the query. At the ingestion step, the goal is to store everything for correction or supplier feedback—**not to force everything into target types prematurely**.

### 5.1. What Metadata Should a Batch Track?

In real projects, beyond `batch_id` and `row_no`, batches typically store:

- **Source/filename**, receipt timestamp, uploader, format version.
- **File checksum** or content fingerprint to detect duplicate uploads.
- Expected row count, actual received row count.
- Approver identity, approval timestamp, `STRICT`/`PARTIAL` policy.
- Lifecycle statuses (**STAGED, VALIDATED, APPROVED, PUBLISHED, FAILED/CANCELLED**) and state-transition timestamps.
- Counts of inserted, updated, skipped, and rejected rows.

In our practice tables, we include only a few essential fields. Do not assume this minimal example suffices as a full production audit/reconciliation system.

### 5.2. Treat the Batch as the Operational Unit

Instead of recording only “imported 100 products,” track **which batch those 100 products came from**. Batches let you:

1. Keep records from closely spaced file uploads cleanly separated.
2. Preview and approve **one exact import run**.
3. Trace an updated product back to the exact file and line number.
4. Publish or cancel a specific, well-defined dataset.
5. Retry safely after network drops or connection failures.

## 6. Normalize Before Validating

Normalization expresses equivalent values in a consistent format. For example:

~~~text
' p-100 '   → 'P-100'
'vpp'       → 'VPP'
'  Notebook ' → 'Notebook'
'YES'       → 'yes'
~~~

In PostgreSQL:

~~~sql
SELECT
    row_no,
    NULLIF(UPPER(BTRIM(raw_sku)), '') AS sku,
    NULLIF(BTRIM(raw_product_name), '') AS product_name,
    NULLIF(UPPER(BTRIM(raw_category_code)), '') AS category_code,
    NULLIF(BTRIM(raw_unit_price), '') AS price_text,
    LOWER(NULLIF(BTRIM(raw_active), '')) AS active_text
FROM demo_product_stage
WHERE batch_id = 'CAT-2026-09-A'
ORDER BY row_no;
~~~

Functions used:

- **BTRIM(text)** strips leading/trailing whitespace (or specified characters).
- **UPPER** uppercases SKU/category codes for case-insensitive matching.
- **LOWER** standardizes text representations of Booleans.
- **NULLIF(value, '')** turns empty post-trim strings into `NULL` for required-field checks.

These rules are **governed by this product domain**. Not every identifier may be uppercased: secret keys, passwords, tokens, or case-sensitive IDs **must never** be normalized arbitrarily. Verify source and target conventions first.

### 6.1. Normalization Does Not Mean Guessing

The price `'120000'` parses cleanly. Yet `'120,000'` could mean “one hundred twenty thousand” in one locale or “one hundred twenty point zero” in another.

Never strip commas or currency symbols blindly without a **source data contract**. In this lesson, accepted prices are **non-negative decimal digits with an optional dot and up to 2 fractional digits**.

## 7. Conditional Conversion of Numbers and Booleans

If you run:

~~~sql
SELECT raw_unit_price::NUMERIC(12, 2)
FROM demo_product_stage;
~~~

the query fails at `raw_unit_price = 'abc'`. To classify each row safely, check the format first and **only then CAST**:

~~~sql
CASE
    WHEN price_text ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
    THEN price_text::NUMERIC(12, 2)
    ELSE NULL::NUMERIC(12, 2)
END AS unit_price_vnd
~~~

In PostgreSQL, the **`~`** operator evaluates a regular expression. This pattern accepts:

- **1 to 10 integer digits**.
- An optional fractional part starting with a dot.
- If a fractional part is present, **1 or 2 digits**.

The 10-integer-digit limit aligns with the target column's **`NUMERIC(12,2)`**: up to 12 total significant digits, 2 of which are fractional. This is a **strict input format rule**; strings padded with many leading zeros might be rejected even if the resulting numeric value is small. Adjust the rule if leading zeros are permitted by your source.

**A price of `0`** passes the format check, yet fails the **business rule `unit_price_vnd > 0`** in the next step. Keep these two check layers distinct:

| Check Layer | Question | Example |
| --- | --- | --- |
| **Format / Type** | Can this string parse as a valid number? | `'abc'` → no |
| **Value Domain** | Does the parsed number satisfy business rules? | `0` → no |

### 7.1. Booleans from Text Sources

Suppose the source only allows:

~~~text
true, false, 1, 0, yes, no
~~~

We write:

~~~sql
CASE
    WHEN active_text IN ('true', '1', 'yes') THEN TRUE
    WHEN active_text IN ('false', '0', 'no') THEN FALSE
    ELSE NULL::BOOLEAN
END AS active_flag
~~~

The string **`'maybe'`** becomes `NULL` in the **intermediate review result**, and then receives error code **`INVALID_ACTIVE`**. Here `NULL` signals a **conversion failure**, not a valid value to write into the target's `NOT NULL` `active_flag` column.

If an empty `raw_active` is meant to default to `TRUE`, encode that rule explicitly. Never silently map unrecognized strings to `FALSE` or `TRUE`.

## 8. Validating All Rules and Saving the Review Results

Let's create a temporary table **`demo_product_review`** from the normalized, parsed, and validated raw data. This table captures the validation results of **batch `CAT-2026-09-A`** at execution time; it is a **point-in-time snapshot**, not an auto-updating `VIEW`.

~~~sql
CREATE TEMP TABLE demo_product_review AS
WITH
    normalized AS (
        SELECT
            batch_id,
            row_no,
            NULLIF(UPPER(BTRIM(raw_sku)), '') AS sku,
            NULLIF(BTRIM(raw_product_name), '') AS product_name,
            NULLIF(UPPER(BTRIM(raw_category_code)), '') AS category_code,
            NULLIF(BTRIM(raw_unit_price), '') AS price_text,
            LOWER(NULLIF(BTRIM(raw_active), '')) AS active_text
        FROM demo_product_stage
        WHERE batch_id = 'CAT-2026-09-A'
    ),
    parsed AS (
        SELECT
            n.*,
            CASE
                WHEN n.price_text ~
                     '^[0-9]{1,10}([.][0-9]{1,2})?$'
                THEN n.price_text::NUMERIC(12, 2)
                ELSE NULL::NUMERIC(12, 2)
            END AS unit_price_vnd,
            CASE
                WHEN n.active_text IN ('true', '1', 'yes')
                    THEN TRUE
                WHEN n.active_text IN ('false', '0', 'no')
                    THEN FALSE
                ELSE NULL::BOOLEAN
            END AS active_flag
        FROM normalized AS n
    ),
    counted AS (
        SELECT
            p.*,
            COUNT(*) OVER (
                PARTITION BY p.batch_id, p.sku
            ) AS sku_occurrences
        FROM parsed AS p
    )
SELECT
    c.*,
    CASE
        WHEN c.sku IS NULL
            THEN 'MISSING_SKU'
        WHEN LENGTH(c.sku) > 30
            THEN 'SKU_TOO_LONG'
        WHEN c.product_name IS NULL
            THEN 'MISSING_NAME'
        WHEN LENGTH(c.product_name) > 120
            THEN 'NAME_TOO_LONG'
        WHEN c.category_code IS NULL
          OR NOT EXISTS (
              SELECT 1
              FROM demo_categories AS cat
              WHERE cat.category_code = c.category_code
          )
            THEN 'UNKNOWN_CATEGORY'
        WHEN c.unit_price_vnd IS NULL
            THEN 'INVALID_PRICE'
        WHEN c.unit_price_vnd <= 0
            THEN 'NON_POSITIVE_PRICE'
        WHEN c.active_flag IS NULL
            THEN 'INVALID_ACTIVE'
        WHEN c.sku_occurrences > 1
            THEN 'DUPLICATE_SKU_IN_BATCH'
        ELSE NULL
    END AS error_code
FROM counted AS c;
~~~

This CTE pipeline has four clear stages:

1. **normalized:** standardizes text fields by convention.
2. **parsed:** conditionally converts prices and active flags.
3. **counted:** counts occurrences of each normalized SKU within the batch.
4. **Final SELECT:** assigns a **highest-priority error code**, or `NULL` if valid.

### 8.1. Why Check Duplicates After Normalization?

Two inputs:

~~~text
'P-101'
' p-101 '
~~~

look different raw, yet both normalize to **`P-101`**. Counting duplicates on `raw_sku` would miss the collision. Counting via:

~~~sql
COUNT(*) OVER (PARTITION BY batch_id, sku)
~~~

catches rows in the same batch that share a **normalized SKU**.

### 8.2. Why Use NOT EXISTS to Validate Categories?

~~~sql
NOT EXISTS (
    SELECT 1
    FROM demo_categories AS cat
    WHERE cat.category_code = c.category_code
)
~~~

This lets us attach **`UNKNOWN_CATEGORY`** prior to writing into the target table. Relying solely on the `FOREIGN KEY` during `INSERT` would abort the whole write without producing a clear per-row diagnostic report.

**Concurrency note:** if a category was valid at review time yet modified or deleted before publishing, the review snapshot goes stale. The target `FOREIGN KEY` remains essential, and critical pipelines should revalidate against current references at publish time.

### 8.3. One Error Code or Multiple Error Codes per Row?

Our example uses an ordered **`CASE`**, assigning **one primary error** per row. If a row lacks an SKU and also has a bad price, `CASE` reports **`MISSING_SKU`** without listing the price error.

Production systems can record **multiple errors per row**, e.g., an errors table keyed by **`(batch_id, row_no, error_code)`** or an array of error codes. That is a UX/quality-control design choice; just remember **never to assume a single reported error proves all other fields on that row are valid**.

## 9. Previewing Accepted and Rejected Counts

After creating `demo_product_review`:

~~~sql
SELECT
    row_no,
    sku,
    product_name,
    category_code,
    unit_price_vnd,
    active_flag,
    error_code
FROM demo_product_review
ORDER BY row_no;
~~~

Expected result codes:

| row_no | Normalized SKU | error_code | Handling |
| ---: | --- | --- | --- |
| 1 | P-100 | NULL | Accepted |
| 2 | P-101 | DUPLICATE_SKU_IN_BATCH | Rejected |
| 3 | P-102 | NULL | Accepted |
| 4 | P-101 | DUPLICATE_SKU_IN_BATCH | Rejected |
| 5 | P-103 | UNKNOWN_CATEGORY | Rejected |
| 6 | P-104 | INVALID_PRICE | Rejected |
| 7 | NULL | MISSING_SKU | Rejected |
| 8 | P-105 | NON_POSITIVE_PRICE | Rejected |
| 9 | P-106 | INVALID_ACTIVE | Rejected |
| 10 | P-107 | NULL | Accepted |

Summary totals:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE error_code IS NULL) AS valid_rows,
    COUNT(*) FILTER (WHERE error_code IS NOT NULL) AS rejected_rows
FROM demo_product_review;
~~~

Result:

| total_rows | valid_rows | rejected_rows |
| ---: | ---: | ---: |
| **10** | **3** | **7** |

Breakdown by reason:

~~~sql
SELECT
    COALESCE(error_code, 'VALID') AS row_result,
    COUNT(*) AS row_count
FROM demo_product_review
GROUP BY error_code
ORDER BY row_result;
~~~

In this dataset, **`DUPLICATE_SKU_IN_BATCH = 2`**, and each of **`MISSING_SKU`, `UNKNOWN_CATEGORY`, `INVALID_PRICE`, `NON_POSITIVE_PRICE`, `INVALID_ACTIVE`** has 1 row.

### 9.1. Viewing Raw Inputs Alongside Validation Results

To send actionable feedback back to the data provider:

~~~sql
SELECT
    s.row_no,
    s.raw_sku,
    s.raw_unit_price,
    s.raw_active,
    r.sku AS normalized_sku,
    r.error_code
FROM demo_product_stage AS s
JOIN demo_product_review AS r
    ON r.batch_id = s.batch_id
   AND r.row_no = s.row_no
WHERE s.batch_id = 'CAT-2026-09-A'
  AND r.error_code IS NOT NULL
ORDER BY s.row_no;
~~~

Never report just “7 invalid rows.” **`row_no`, original raw values, and error code** are essential for fixing the source file and reconciling with upstream systems.

## 10. Deciding How to Handle Duplicate Keys Inside a Batch

Product `P-101` appears on **two lines** priced at 250,000 and 270,000 VND. There are at least three reasonable policies:

1. **Reject all duplicate rows:** ask the sender to resolve which price is correct.
2. **Keep the last row in the file:** valid if the data contract states later lines supersede earlier ones.
3. **Keep the row with the latest version/updated timestamp:** valid if the source provides a reliable `version` or `updated_at` column.

Our main example chooses **rejecting both duplicate rows**. Since the prices differ, arbitrarily picking the first or last row without an agreed rule would apply an unapproved price.

If the business explicitly defines “the row with the largest `row_no` wins,” you can rank them:

~~~sql
SELECT
    batch_id,
    row_no,
    sku,
    unit_price_vnd,
    ROW_NUMBER() OVER (
        PARTITION BY batch_id, sku
        ORDER BY row_no DESC
    ) AS sku_choice
FROM demo_product_review
WHERE sku IS NOT NULL
ORDER BY sku, row_no;
~~~

For `P-101`, `row_no = 4` receives `sku_choice = 1` and `row_no = 2` receives `2`. **This merely illustrates an alternative policy**—it does not automatically mark `P-101` valid in our existing review table. Adopting “last row wins” requires **redesigning the validation query** so only one row per SKU enters `UPSERT`.

> In PostgreSQL, an `INSERT ... ON CONFLICT DO UPDATE` statement receiving multiple input rows with the same target key fails because the same target row cannot be updated twice in one command. Never use `UPSERT` as a substitute for resolving duplicate SKUs **within the batch itself**.

## 11. Approving a Batch: Distinct from COMMIT

Before updating target tables, an operator should verify:

- Did the file come from the right source with the expected row count?
- How many rows passed vs. failed?
- Are updates to existing SKUs valid?
- Has the partial-import policy been authorized?
- Was the batch modified after review?

In our example, suppose the approver **authorizes applying the 3 valid rows** and logging the 7 rejected rows. We transition the batch status from `STAGED` to `APPROVED`:

~~~sql
UPDATE demo_import_batches
SET
    status = 'APPROVED',
    approved_at = clock_timestamp()
WHERE batch_id = 'CAT-2026-09-A'
  AND status = 'STAGED';
~~~

This only **simulates the approval step** so we can continue practicing. In production, letting anyone with `UPDATE` access on the batches table flip status to `APPROVED` is insufficient governance. You need **role-based access control, approver identity, change-request logs, and audit trails** matching the risk of the data.

### 11.1. An Approved Snapshot Must Not Change Silently

**`demo_product_review`** is a temporary table built at a point in time. If someone subsequently edits `demo_product_stage` or `demo_categories`, the review table **does not auto-refresh**.

When time elapses between review and publish:

1. Lock batch contents once submitted for approval, or store a **version/checksum**.
2. Record **which exact validation snapshot** the approver reviewed.
3. At publish time, **re-verify** rules that depend on external reference tables if needed.
4. Guard target tables with `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, and `CHECK`.
5. Ensure the publish job never publishes an **outdated review** against altered staging data.

In this lab, we proceed directly within the same session without modifying staging data. Do not assume this `TEMP TABLE` setup suffices for multi-hour or multi-user approval workflows.

## 12. Publishing Valid Rows Inside One Transaction

Once a batch reaches `APPROVED`, publishing must ensure **all related changes `COMMIT` together**: recording rejections, writing accepted products, and updating batch status.

### 12.1. Complete Publish Transaction Script

~~~sql
BEGIN;

-- Lock the batch and confirm it is still APPROVED.
DO $$
DECLARE
    v_status   TEXT;
    v_expected INTEGER;
    v_actual   INTEGER;
BEGIN
    SELECT status, expected_rows
    INTO v_status, v_expected
    FROM demo_import_batches
    WHERE batch_id = 'CAT-2026-09-A'
    FOR UPDATE;

    IF v_status IS DISTINCT FROM 'APPROVED' THEN
        RAISE EXCEPTION
            'Batch CAT-2026-09-A is not in APPROVED status: %',
            v_status;
    END IF;

    SELECT COUNT(*)
    INTO v_actual
    FROM demo_product_stage
    WHERE batch_id = 'CAT-2026-09-A';

    IF v_actual <> v_expected THEN
        RAISE EXCEPTION
            'Actual row count % differs from expected %',
            v_actual, v_expected;
    END IF;
END;
$$;

-- Record rejected rows for traceability.
DELETE FROM demo_product_rejections
WHERE batch_id = 'CAT-2026-09-A';

INSERT INTO demo_product_rejections
    (batch_id, row_no, error_code)
SELECT batch_id, row_no, error_code
FROM demo_product_review
WHERE batch_id = 'CAT-2026-09-A'
  AND error_code IS NOT NULL;

-- Write only rows that passed validation.
INSERT INTO demo_products
    (sku, product_name, category_code,
     unit_price_vnd, active_flag)
SELECT
    sku,
    product_name,
    category_code,
    unit_price_vnd,
    active_flag
FROM demo_product_review
WHERE batch_id = 'CAT-2026-09-A'
  AND error_code IS NULL
ON CONFLICT (sku) DO UPDATE
SET
    product_name   = EXCLUDED.product_name,
    category_code  = EXCLUDED.category_code,
    unit_price_vnd = EXCLUDED.unit_price_vnd,
    active_flag    = EXCLUDED.active_flag,
    updated_at     = clock_timestamp()
WHERE (
    demo_products.product_name,
    demo_products.category_code,
    demo_products.unit_price_vnd,
    demo_products.active_flag
) IS DISTINCT FROM (
    EXCLUDED.product_name,
    EXCLUDED.category_code,
    EXCLUDED.unit_price_vnd,
    EXCLUDED.active_flag
);

-- Mark batch PUBLISHED in the exact same transaction as target writes.
UPDATE demo_import_batches
SET
    status = 'PUBLISHED',
    published_at = clock_timestamp()
WHERE batch_id = 'CAT-2026-09-A'
  AND status = 'APPROVED';

COMMIT;
~~~

When **`COMMIT` succeeds**, three updates occur atomically in one transaction:

1. Rejections table records **7 rejected rows**.
2. Products table applies **3 valid rows**: **P-100, P-102, P-107**.
3. Batch status transitions to **PUBLISHED**.

In our sample data:

- **P-100** and **P-102** are **two newly inserted products**.
- **P-107** already existed, so it is **updated** to name “USB-C Charger”, price 180,000 VND, and `active_flag = FALSE`.
- Neither `P-101` row is used to guess a price because the review policy rejected both.

**If any statement in the transaction fails**, the transaction cannot commit normally; in PostgreSQL, after an error you must **`ROLLBACK`** to clear the failed transaction. Never try to `COMMIT` an aborted transaction.

### 12.2. Why Use ON CONFLICT?

**`ON CONFLICT (sku)`** expresses the rule:

- If SKU does not exist, **INSERT**.
- If SKU already exists, **UPDATE the approved fields**.

In PostgreSQL, **`EXCLUDED.column_name`** refers to the incoming value that attempted to `INSERT` and hit the unique-key conflict. This is PostgreSQL syntax, not universal SQL.

The clause:

~~~sql
WHERE (
    demo_products.product_name,
    demo_products.category_code,
    demo_products.unit_price_vnd,
    demo_products.active_flag
) IS DISTINCT FROM (
    EXCLUDED.product_name,
    EXCLUDED.category_code,
    EXCLUDED.unit_price_vnd,
    EXCLUDED.active_flag
)
~~~

updates only when at least one field actually changed, avoiding unnecessary writes and `updated_at` bumps. Keep that column list synchronized whenever new updatable fields are added.

**Not every import should UPDATE.** If a batch is strictly for inserting new SKUs, use **`ON CONFLICT (sku) DO NOTHING`** or flag existing SKUs as review errors. “Update on conflict” is a business policy, not an automatic default of staging.

### 12.3. Verify Results After Publishing

~~~sql
SELECT
    sku,
    product_name,
    category_code,
    unit_price_vnd,
    active_flag
FROM demo_products
ORDER BY sku;
~~~

Result:

| sku | product_name | category_code | unit_price_vnd | active_flag |
| --- | --- | --- | ---: | --- |
| P-100 | Notebook | VPP | 120000 | TRUE |
| P-102 | USB 64GB | DT | 90000 | TRUE |
| P-107 | USB-C Charger | DT | 180000 | FALSE |

Total rows in `demo_products` is **3**, because `P-107` existed initially, two new SKUs were added, and `P-107` was updated. **Three valid rows do not always mean three newly inserted rows.**

Check batch status and rejection counts:

~~~sql
SELECT batch_id, import_policy, status, expected_rows
FROM demo_import_batches;

SELECT
    batch_id,
    COUNT(*) AS rejected_rows
FROM demo_product_rejections
GROUP BY batch_id;
~~~

Status is **PUBLISHED**, and rejected rows count is **7**.

### 12.4. Relationship Between Approval and Transactions

Approvers decide **what is allowed to apply**; transactions ensure **the corresponding writes apply together or roll back together**. If product writes succeed while the batch status update fails without a transaction, the system lands in an inconsistent state where target tables changed yet the batch still looks unpublished.

Therefore, for any batch touching multiple target or audit tables, **wrapping all consistent updates inside one transaction** is essential.

## 13. STRICT Policy: Either Everything Is Valid or Nothing Publishes

Not every domain allows partial imports. For example, accounting schedules or coordinated price lists may require **every single row to be valid before publishing**.

A `STRICT` check queries:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE error_code IS NOT NULL) AS error_rows
FROM demo_product_review;
~~~

If `error_rows` is **greater than 0**, **do not allow publishing**. With our sample dataset (`error_rows = 7`), a `STRICT` policy must reject the entire batch.

PostgreSQL example blocking the transaction:

~~~sql
-- Illustrates STRICT; with the current sample batch, DO will RAISE EXCEPTION.
-- Do not run as a successful publish flow while 7 errors remain.
BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM demo_product_review
        WHERE error_code IS NOT NULL
    ) THEN
        RAISE EXCEPTION
            'STRICT import: batch contains error rows and cannot be published';
    END IF;
END;
$$;

-- Official INSERT statements may only run after STRICT validation
-- passes inside the transaction.

ROLLBACK;
~~~

Running that block against invalid rows raises an exception; **`ROLLBACK`** closes the aborted transaction. In real applications, validation and target publishing must follow strict programmatic control rather than relying on humans ignoring error alerts.

Comparing the two policies:

| Aspect | STRICT / All-or-Nothing | PARTIAL / Partial Import |
| --- | --- | --- |
| One bad row | **Blocks the entire batch** | Rejects bad row; valid rows may proceed |
| Best suited for | Datasets requiring whole-batch consistency | Independent row-level records |
| Error recovery | Fix batch and revalidate all rows | Fix rejected rows and re-import under control |
| Business risk | Delays entire batch over one typo | Some items publish ahead of others |
| Reporting needed | Per-row error codes, batch status | Error codes, accepted/rejected counts, reconciliation |

For tightly coupled entities such as **orders and order lines**, partial acceptance **at the raw CSV row level** can produce incomplete orders missing items. In those cases, define the acceptance policy at the **business entity unit** rather than per CSV line.

## 14. Temporary vs. Persistent Staging Tables

In practice labs, **`CREATE TEMP TABLE`** is clean and safe. Understand the lifecycle differences:

| Type | Lifecycle | Suitable Use Cases |
| --- | --- | --- |
| **TEMP TABLE** | Scoped to a single DB session per DBMS rules | Experiments and single-connection transformations |
| **Persistent staging table** | Persists until purged by retention policy | Multi-session ingestion, human approval, audit, retries |
| **Review snapshot table** | Design choice: temporary or persistent | Auditing the exact validated/approved dataset |
| **Target business table** | Official published data | Read by apps, APIs, and reports |

An ingestion job loading a CSV, a reviewer approving in a web UI, and a background worker publishing hours later **cannot rely on a `TEMP` table owned by the uploader's connection**, because other connections cannot see session-local temp tables.

**Production designs typically use a dedicated staging schema**, for example:

~~~sql
-- Conceptual PostgreSQL pattern; no need to run in the lab:
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE staging.product_rows (
    batch_id   TEXT NOT NULL,
    row_no     INTEGER NOT NULL,
    raw_sku    TEXT,
    raw_price  TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (batch_id, row_no)
);
~~~

In production, add foreign keys to batches, role-based permissions, audit columns, retention/purge policies, and constraints. This snippet illustrates **persistent staging** only, not a full production schema.

### 14.1. Protecting Sensitive Data in Staging

Raw tables may contain PII, identifiers, or unpublished partner pricing. Never treat staging as “open to everyone” merely because it is unvalidated. You need:

- Role-based permissions separating upload, approval, publishing, and error triage.
- Encryption and appropriate retention/deletion policies.
- Restrictions against exporting raw lines containing personal data freely.
- Protection against building unchecked dynamic SQL from raw cell values.
- Audit logging of approval and status-change events by user role.

**Untrusted data still requires full information security controls.**

## 15. Loading CSV into Staging with COPY or \copy

Our lab used `INSERT` to avoid external files. In PostgreSQL, **`COPY`** loads CSV data into staging columns directly.

Suppose a file contains:

~~~text
batch_id,row_no,raw_sku,raw_product_name,raw_category_code,raw_unit_price,raw_active
CAT-2026-09-A,1, p-100 ,Notebook,vpp,120000,yes
CAT-2026-09-A,2,P-101,Mouse,DT,250000,true
...
~~~

Server-side SQL **`COPY`**:

~~~sql
-- Path is illustrative; the file must exist on the DB server host.
COPY demo_product_stage
    (batch_id, row_no, raw_sku, raw_product_name,
     raw_category_code, raw_unit_price, raw_active)
FROM '/server/path/catalog.csv'
WITH (FORMAT CSV, HEADER TRUE);
~~~

**`COPY ... FROM '/server/path/...'`** reads from the **PostgreSQL server host** and requires server-side file permissions. Do not expect it to read a path on an end user's laptop just because the user typed that path.

In **`psql`**, use the **`\copy`** meta-command to stream from the client side:

~~~text
\copy demo_product_stage (batch_id, row_no, raw_sku, raw_product_name, raw_category_code, raw_unit_price, raw_active) FROM '/client/path/catalog.csv' WITH (FORMAT csv, HEADER true)
~~~

**`\copy` is a `psql` client command**, not standard SQL accepted by every database driver. From application code, use your driver's streaming `COPY` API or DBMS-supported bulk-insert interface.

### 15.1. Loading a File Does Not Mean Publishing

Once `COPY` finishes, rows only sit in **`demo_product_stage`**. The database has **not** yet:

- Cast `raw_unit_price` to `NUMERIC`.
- Decided which SKUs to update.
- Validated category references.
- Resolved duplicates.
- Enforced `PARTIAL`/`STRICT` approval policies.

Normalization, validation, review, and the publish transaction handle all of those.

### 15.2. Structural CSV Errors

Staging with `TEXT` columns tolerates **cell value** errors, yet malformed CSV syntax can still break `COPY`: extra/missing columns, unclosed quotes, wrong delimiters, or bad character encoding.

If upstream CSVs lack guaranteed structural quality, run a **dedicated file-parsing step** before inserting into staging, or use an import parser that captures malformed lines. Distinguish **file-parsing errors** from **validated cell-value errors**.

## 16. Reloads, Network Failures, and Idempotency

An import worker might lose its connection right after sending `COMMIT`. The application cannot be sure whether the batch published. Blindly re-running could overwrite updates, duplicate audit logs, or cause unwanted side effects.

**Idempotency** in data ingestion means repeating the exact same logical request **does not produce unintended extra business effects**.

Layers of protection:

1. **Unique `batch_id`** in the batches table.
2. **Unique `(batch_id, row_no)`** in raw staging.
3. **Unique `SKU`** in the products table.
4. **Batch status** blocking re-publication of an already `PUBLISHED` batch.
5. **`ON CONFLICT`** defining behavior when products already exist.
6. **Transactions** binding product writes, rejections, and batch status into one atomic unit.

In Section 12's publish script, the `DO` block requires `APPROVED` status. After a successful `COMMIT`, `status = 'PUBLISHED'`, so re-running the script is **blocked** at the status check.

If a job fails due to a dropped connection, **read back batch status and audit logs** before deciding whether to retry publishing. Never infer from a missing client response that `COMMIT` definitely failed.

### 16.1. ON CONFLICT Alone Does Not Make the Whole Pipeline Idempotent

`ON CONFLICT` handles duplicate SKUs, yet does not automatically prevent:

- Sending notification emails/webhooks twice.
- Re-approving a batch after staging contents changed.
- Two jobs using the same batch while reading different snapshots.
- An `UPSERT` bumping `updated_at` repeatedly when no values changed.
- Auxiliary tables receiving duplicate `INSERT`s without unique keys.

Proper design relies on **business keys, batch state machines, and transaction control**—not a single SQL clause.

### 16.2. Verify Content on File Re-Upload

If a file loads under a fixed `batch_id`, retries might use:

~~~sql
-- Illustrates row-level duplicate prevention during reload:
INSERT INTO demo_product_stage
    (batch_id, row_no, raw_sku, raw_product_name,
     raw_category_code, raw_unit_price, raw_active)
VALUES
    ('CAT-2026-09-A', 1, ' p-100 ', 'Notebook', 'vpp', '120000', 'yes')
ON CONFLICT (batch_id, row_no) DO NOTHING;
~~~

However, **`DO NOTHING`** only prevents key errors; if the same `batch_id`/`row_no` arrives with **different content**, it silently keeps the old row. When file integrity matters, compare **checksums/fingerprints** or field values before accepting a retry.

**Never reuse an old `batch_id` to upload a modified file version** without an explicit versioning scheme.

## 17. When Rejected Rows Are Fixed After Review

Suppose the supplier fixes:

- `row_no` 6: price `'abc'` → `'90000'`.
- `row_no` 9: active `'maybe'` → `'true'`.
- `row_no` 5: category `SACH` replaced with `VPP`, or a new category is added.

Do not simply edit columns directly in **`demo_product_review`** and publish, because review is a **derived output** of raw staging and validation rules. Editing review rows directly breaks traceability between raw inputs and published data.

A sound correction cycle is:

1. Ingest the corrected file or create a **new batch version**.
2. Record the source and who submitted the correction.
3. Load raw staging for the new version.
4. Re-run normalization/validation to produce a fresh review snapshot.
5. Inspect previously rejected or modified rows.
6. Approve the corrected batch version for publishing.

**Never publish using an old review snapshot after raw data changed.** In our lab, batch A is already `PUBLISHED`; to practice with a corrected file, create a separate **batch B** so `PUBLISHED` semantics stay intact.

### 17.1. Quarantined Errors Need Full Context

`demo_product_rejections` stores only **`batch_id, row_no, error_code`**. Raw values remain available in `demo_product_stage` during our session, so we can `JOIN` to investigate.

In production, if staging tables are purged quickly, the quarantine table must keep enough context—or link to a **durably archived source file**. Keep error codes stable for systems and pair them with clear human-readable descriptions.

## 18. Do Not Confuse Batch Errors with Transaction Errors

Three kinds of failures are often conflated:

| Failure Type | Example | How to Handle |
| --- | --- | --- |
| **Input data error** | Price `'abc'`, empty SKU, unknown category | Flag per row; request source fix or apply `PARTIAL` |
| **Governance / control error** | Batch unapproved, edited after approval | Block publish; never auto-promote status |
| **Target transaction error** | Constraint violation, deadlock, dropped connection | `ROLLBACK`, inspect state, retry safely per policy |

Data issues should be caught in staging, yet the target table can still reject a row via **final constraints**. That is not a contradiction: staging gives friendly row-level feedback, while database constraints protect integrity against concurrent changes and unforeseen edge cases.

### 18.1. Do Not Misuse SAVEPOINT to Accidentally Turn STRICT into Partial

Some systems use **`SAVEPOINT`** to isolate small failing groups. While useful in select imports, never silently turn a **`STRICT`** policy into “keep whatever didn't error” simply because `ROLLBACK TO SAVEPOINT` lets you continue.

**Atomicity boundaries must match business units.** If an order and its lines form one indivisible unit, any `SAVEPOINT`/transaction boundary must wrap the whole **order**, not individual CSV lines.

## 19. Concurrency Checks: Two Workers Publishing the Same Batch

With multiple background workers, race conditions can happen:

~~~text
Worker A                         Worker B
   |                                |
reads APPROVED batch             reads APPROVED batch
   |                                |
writes products                  writes products
   |                                |
updates status                   updates status
~~~

If both read the status without locking and coordination, the same batch can run twice or overwrite changes.

### 19.1. Lock the Batch When Publishing

In our example, we used:

~~~sql
SELECT status, expected_rows
FROM demo_import_batches
WHERE batch_id = 'CAT-2026-09-A'
FOR UPDATE;
~~~

**`FOR UPDATE`** acquires a row lock on the batch inside the PostgreSQL transaction. If two transactions attempt to lock the same batch row, the second waits (or handles lock rules). Once the first commits and sets status to `PUBLISHED`, the second **re-reads and sees the batch is no longer `APPROVED`**.

**Note:** locking the batch only stops two workers racing on **that exact batch**. Two **different batches** can still both contain SKU `P-107` and race to update it. Primary keys and conflict clauses preserve database-level consistency, while **which batch wins** must be decided by business rules.

### 19.2. Contention Between Different Batches

Example:

- Batch A sets SKU `P-107` to 180,000.
- Batch B sets SKU `P-107` to 175,000.

With a naive “last `COMMIT` wins” `UPSERT`, the final price depends on worker timing—**unacceptable** if Batch B carries older business data than Batch A.

Options to consider:

- Carry **`source_version`** or **`effective_at`** and update only if newer.
- Compare **source `updated_at`**, never job execution time.
- Route conflicting SKUs across open batches through a dedicated review step.
- Block concurrent publication of overlapping SKUs under strict controls.
- Choose appropriate isolation levels and deadlock/conflict retry logic.

Never let **network latency or worker scheduling order** silently decide product pricing.

## 20. Approving Existing Records: Previewing UPDATE vs. INSERT

Within a batch, not every valid row is a new product. Before approval, preview which rows are **inserts**, **updates**, and **no-ops**.

Preview query:

~~~sql
SELECT
    r.row_no,
    r.sku,
    CASE
        WHEN p.sku IS NULL THEN 'INSERT'
        WHEN (
            p.product_name,
            p.category_code,
            p.unit_price_vnd,
            p.active_flag
        ) IS DISTINCT FROM (
            r.product_name,
            r.category_code,
            r.unit_price_vnd,
            r.active_flag
        ) THEN 'UPDATE'
        ELSE 'UNCHANGED'
    END AS proposed_action,
    p.unit_price_vnd AS old_price_vnd,
    r.unit_price_vnd AS new_price_vnd,
    p.active_flag AS old_active,
    r.active_flag AS new_active
FROM demo_product_review AS r
LEFT JOIN demo_products AS p
    ON p.sku = r.sku
WHERE r.error_code IS NULL
ORDER BY r.row_no;
~~~

**If run before Section 12**, expected output:

| row_no | sku | proposed_action | old_price_vnd | new_price_vnd |
| ---: | --- | --- | ---: | ---: |
| 1 | P-100 | INSERT | NULL | 120000 |
| 3 | P-102 | INSERT | NULL | 90000 |
| 10 | P-107 | UPDATE | 160000 | 180000 |

**If run after Section 12**, all three SKUs already match the target, so they classify as **UNCHANGED**. This demonstrates that **previews are point-in-time snapshots**: once the target table changes, “will this INSERT or UPDATE?” changes too.

In long-running approvals, decide whether approvers sign off on **absolute new values** or **a delta from the old values they saw**. If verifying against old values matters, use **optimistic concurrency** or conditional updates checking the approved baseline version.

## 21. INSERT ... SELECT vs. INSERT ... VALUES in Staging Pipelines

**`INSERT ... VALUES`** fits a small set of explicit literals:

~~~sql
INSERT INTO demo_categories(category_code, category_name)
VALUES ('PK', 'Accessories');
~~~

**`INSERT ... SELECT`** fits when inputs already reside in a table or query result:

~~~sql
-- Illustrates concept; apply with proper batch status and transaction checks.
INSERT INTO demo_products
    (sku, product_name, category_code, unit_price_vnd, active_flag)
SELECT
    sku, product_name, category_code, unit_price_vnd, active_flag
FROM demo_product_review
WHERE error_code IS NULL
ON CONFLICT (sku) DO NOTHING;
~~~

`INSERT ... SELECT` moves **multiple valid rows** in one statement while `SELECT` enforces eligibility filters. Note this snippet uses **`DO NOTHING`**, unlike Section 12's `UPSERT` updating `P-107`. **Do not re-run it after the batch is `PUBLISHED` treating it as a fresh import**.

**Key takeaway:** once staging is in place, publishing normally looks like **`INSERT INTO target(columns) SELECT ... FROM approved_rows`**, not hand-writing giant `VALUES` lists.

## 22. Importing Parent–Child Related Data

A harder pattern is **orders and order line items**. Files might look like:

~~~text
orders.csv:
external_order_no, customer_code, ordered_on
EXT-001, C-10, 2026-09-01

order_items.csv:
external_order_no, line_no, sku, quantity
EXT-001, 1, P-100, 2
EXT-001, 2, P-102, 1
~~~

Inserting order lines before the parent order exists violates the `FOREIGN KEY`. Inserting the parent order and committing before validating lines leaves **orphan orders missing items**.

A sound staging workflow:

1. Load **`orders_raw`** and **`order_items_raw`** under the same `batch_id`.
2. Validate **external order numbers**, customers, SKUs, quantities, line counts, and uniqueness of **`(external_order_no, line_no)`**.
3. Verify **every line item has a valid parent order** in the batch or target table.
4. Choose the **acceptance granularity**: whole batch, whole order, or business group.
5. Inside one transaction, insert parent orders first and build a **mapping from external order number → internal `order_id`**.
6. Insert child lines using the mapped `order_id`.
7. `COMMIT` only after all constraints and reconciliation checks pass for the entire unit.

Conceptual flow:

~~~text
stg_orders             ─► validated_orders    ─► orders(id)
external_order_no                              │
                                               │ mapping
stg_order_items        ─► validated_items     ─► order_items(order_id)
external_order_no + line_no
~~~

**Never link child lines to orders by guessing auto-increment order.** When the target table generates internal IDs, use PostgreSQL **`RETURNING`** or a reliable mapping CTE/table keyed by the source business key. Never assume auto-increment IDs match file line order.

### 22.1. PARTIAL Policy Must Pick the Right Boundary

Suppose order `EXT-001` has two items, and item 2 has an invalid SKU. If `PARTIAL` operates at the **CSV row level**, the system might import an order with only item 1, corrupting order totals and quantities. A safer policy rejects **all of order `EXT-001`** while still allowing an intact order `EXT-002` to publish.

Thus, the **unit of approval** need not be a single staging row—it may be **an entire order, contract, case file, or related transaction group**.

## 23. Validating Dates, Decimals, and Encoding in Imports

Storing raw columns as `TEXT` preserves original inputs, yet each field still needs a **format contract**.

### 23.1. Dates

Suppose a source sends ISO dates **`YYYY-MM-DD`**. Format checks alone cannot guarantee calendar validity:

~~~text
2026-02-28  → valid date
2026-02-31  → matches digit pattern, yet calendar date does not exist
~~~

In PostgreSQL, casting an invalid date raises an error. When you need to flag **individual invalid-date rows** without aborting the batch, use a safe conversion helper with exception handling in the application layer or a dedicated validation function. Never assume regex alone makes `CAST` safe.

### 23.2. Decimal Numbers

**`NUMERIC(12,2)`** suits monetary amounts requiring exact decimal precision. Avoid `FLOAT`/`DOUBLE` just because raw strings hold numbers, especially when comparing exact monetary thresholds.

Distinguish **malformed price formats** from **valid numbers outside business range**. In our example:

- `'abc'` → `INVALID_PRICE`.
- `'0'` → `NON_POSITIVE_PRICE`.
- `'90000'` → valid `90000.00` price.

### 23.3. Encoding and Special Whitespace

Multilingual text can contain Unicode characters, non-breaking spaces, control characters, or mixed normalization forms. Default `BTRIM` does not automatically strip every Unicode whitespace-like character.

If your data contract requires Unicode normalization or stripping control characters, define explicit rules and consider how they affect identifiers. **Never silently alter sensitive fields or business keys without understanding the impact.**

## 24. Row-Count Controls and Post-Step Reconciliation

Every import pipeline should reconcile counts:

~~~text
Total raw rows
    = accepted rows + rejected rows

Accepted rows
    = inserted rows + updated rows + unchanged matching rows
      (per actual publish rules)
~~~

In our example:

~~~text
Raw:                    10 rows
Accepted:                3 rows
Rejected:                7 rows
New INSERTs:             2 SKUs
Existing UPDATEs:        1 SKU
Total SKUs after publish: 3 SKUs
~~~

**Never confuse valid row counts with newly inserted row counts.** A valid row may update an existing SKU, or perform zero writes if all tracked columns match under `IS DISTINCT FROM`.

Reconciliation query:

~~~sql
SELECT
    (SELECT COUNT(*) FROM demo_product_stage
     WHERE batch_id = 'CAT-2026-09-A') AS raw_count,
    (SELECT COUNT(*) FROM demo_product_review
     WHERE error_code IS NULL) AS valid_count,
    (SELECT COUNT(*) FROM demo_product_review
     WHERE error_code IS NOT NULL) AS invalid_count,
    (SELECT COUNT(*) FROM demo_product_rejections
     WHERE batch_id = 'CAT-2026-09-A') AS recorded_rejections;
~~~

In this single-batch lab, **`review` holds only one batch**, so the two counts on `review` didn't need `batch_id`. In multi-batch production designs, **every reconciliation query must filter on the exact `batch_id`** rather than assuming the review table holds just one run.

### 24.1. Do Not Miscount When One Row Has Multiple Errors

Our main example stores **one `error_code` per row**, so error rows equal rejected rows. If your system stores **multiple errors per row**, `COUNT(*)` on the errors table will exceed the rejected row count. Instead, count:

~~~sql
COUNT(DISTINCT (batch_id, row_no))
~~~

using valid PostgreSQL syntax, or group by row key first. Always distinguish **error message count** from **failed row count**.

## 25. Performance: When Staging Holds Millions of Rows

For small files, a temp table and a few `SELECT`s suffice. At millions or tens of millions of rows, plan for:

- **Bulk imports** via `COPY` or streaming protocols instead of row-by-row `INSERT`s.
- Partitioning or indexing staging by **`batch_id`** when multiple batches coexist.
- Appropriate raw column types—avoid storing oversized unnecessary payloads.
- Set-based normalization and validation rather than per-row query loops.
- Duplicate detection on normalized keys with suitable sort/hash strategies.
- Pre-filtering/deduplicating before joining large lookup tables.
- Tuning transaction sizes, WAL volume, locks, deadlocks, and lock duration.
- Monitoring rejection rates, validation time, publish time, and actual rows written.

### 25.1. Indexes on Staging and Target Tables

For multi-batch staging:

~~~sql
-- Hint for persistent multi-batch staging tables:
CREATE INDEX idx_stage_batch_sku
ON staging.product_rows (batch_id, raw_sku);
~~~

This index speeds up scanning a batch's rows, though because **`raw_sku` requires `UPPER/BTRIM` normalization**, a plain index on `raw_sku` does not optimize normalized SKU lookups. For large tables, add a **persisted normalized column** or an expression index as needed.

On target `demo_products`, `PRIMARY KEY(sku)` already provides the unique index backing `ON CONFLICT`. Do not add a redundant duplicate index on `sku` “just to be safe.”

**Note:** the SQL above references **`staging.product_rows`** from Section 14's conceptual persistent schema; do not run it against the lab's `TEMP` tables without creating that schema.

### 25.2. Oversized Transactions

One transaction performing millions of `UPDATE`s holds extensive locks, balloons WAL, and impacts application latency. Yet arbitrarily splitting into multiple `COMMIT`s breaks all-or-nothing guarantees.

Pick **atomicity boundaries** based on requirements:

- If **all-or-nothing** is mandatory, size the single transaction or use a staging-to-target swap pattern that prevents partial visibility.
- If **independent units** are permitted, publish in smaller audited batches or business chunks.
- When replacing an entire reference dataset, evaluate **build-and-swap** or table/partition swapping per DBMS features after verifying constraints and cutover timing.

Never pick commit sizes purely by row count; weigh **consistency guarantees and recovery behavior**.

### 25.3. EXPLAIN

~~~sql
EXPLAIN
SELECT
    batch_id,
    sku,
    COUNT(*) AS sku_rows
FROM demo_product_review
GROUP BY batch_id, sku
HAVING COUNT(*) > 1;
~~~

In PostgreSQL, inspect scan types and `HashAggregate`/`GroupAggregate` plans. **`EXPLAIN ANALYZE`** actually executes the query to measure runtime statistics, so run it only on representative data under controlled conditions when queries are heavy.

**Correctness and safe publishing come first; optimize using actual plans and measurements.**

## 26. Differences Across SQL DBMSs

The **staging → validate → approve → publish** architecture applies universally, while temp tables, bulk loaders, and `UPSERT` syntax differ across engines.

| Topic | PostgreSQL | MySQL 8.0 | SQL Server | SQLite | Oracle Database |
| --- | --- | --- | --- | --- | --- |
| Temp tables | `CREATE TEMP TABLE` | `CREATE TEMPORARY TABLE` | `#temp` tables or `tempdb` | `CREATE TEMP TABLE` | Global/private temporary tables by version |
| Bulk file load | `COPY`, `psql \copy` | `LOAD DATA` | `BULK INSERT` / `BCP` | CLI/app import APIs | SQL*Loader / external tables |
| UPSERT | **`ON CONFLICT ... DO UPDATE`** | **`ON DUPLICATE KEY UPDATE`** | `UPDATE`+`INSERT` / carefully guarded `MERGE` | **`ON CONFLICT ... DO UPDATE`** | **`MERGE`** or equivalent update/insert |
| Start transaction | `BEGIN` | `START TRANSACTION` | `BEGIN TRANSACTION` | `BEGIN TRANSACTION` | Implicit transaction per Oracle semantics |
| End transaction | `COMMIT`/`ROLLBACK` | `COMMIT`/`ROLLBACK` | `COMMIT`/`ROLLBACK` | `COMMIT`/`ROLLBACK` | `COMMIT`/`ROLLBACK` |
| Filtered count | `COUNT(*) FILTER (WHERE ...)` | Usually `SUM(CASE ...)` | Usually `SUM(CASE ...)` | `FILTER` on supporting versions | `CASE` per Oracle syntax |

### 26.1. PostgreSQL: ON CONFLICT

~~~sql
INSERT INTO demo_products
    (sku, product_name, category_code, unit_price_vnd, active_flag)
SELECT
    sku, product_name, category_code, unit_price_vnd, active_flag
FROM demo_product_review
WHERE error_code IS NULL
ON CONFLICT (sku) DO UPDATE
SET
    product_name = EXCLUDED.product_name,
    unit_price_vnd = EXCLUDED.unit_price_vnd,
    category_code = EXCLUDED.category_code,
    active_flag = EXCLUDED.active_flag;
~~~

This is the set-based pattern. In production, pair it with unchanged-row guards, batch status checks, and transactions as shown in Section 12. Never run this to re-publish an already `PUBLISHED` batch.

### 26.2. MySQL: ON DUPLICATE KEY UPDATE

MySQL supports **`INSERT ... ON DUPLICATE KEY UPDATE`** on primary/unique key collisions. Syntax for referencing proposed input values and conflict behavior varies across MySQL 8.0 releases; check the exact syntax supported in your version.

Conceptual pattern:

~~~sql
-- MySQL 8.0: adapt staging/target tables and version-appropriate alias syntax.
INSERT INTO products (sku, product_name, unit_price_vnd)
SELECT sku, product_name, unit_price_vnd
FROM accepted_products
ON DUPLICATE KEY UPDATE
    product_name = VALUES(product_name),
    unit_price_vnd = VALUES(unit_price_vnd);
~~~

**`VALUES(column)`** here is legacy syntax deprecated in newer MySQL 8.0 releases; in new code, check your version's docs for the recommended row-alias syntax. This example solely contrasts with PostgreSQL's **`EXCLUDED`**—do not copy it verbatim into new systems.

MySQL uses **`LOAD DATA`** for high-speed file ingestion where allowed. Pay attention to encoding, escaping, file privileges, security settings, and storage-engine transaction behavior.

### 26.3. SQL Server

SQL Server commonly uses:

~~~sql
BEGIN TRANSACTION;

-- Check batch status and acquire appropriate lock.
-- UPDATE existing products and INSERT new products.
-- Write audit logs and update batch status.

COMMIT TRANSACTION;
~~~

SQL Server has **`MERGE`**, though under high concurrency and strict correctness requirements you must carefully configure locking/isolation—do not assume `MERGE` prevents all race conditions automatically. Separate `UPDATE` and `INSERT` statements protected by transactions, unique constraints, and appropriate locks are often safer.

For file loading, **`BULK INSERT`** or **`BCP`** works well. `#name` local temp tables differ in scoping and cross-session visibility from PostgreSQL `TEMP` tables.

### 26.4. SQLite

Modern SQLite supports `INSERT ... ON CONFLICT ... DO UPDATE`. `TEMP` tables work well for single-connection staging, though concurrency and file-loading mechanics differ from PostgreSQL.

Conceptual example:

~~~sql
INSERT INTO products (sku, product_name, unit_price_vnd)
SELECT sku, product_name, unit_price_vnd
FROM accepted_products
WHERE TRUE
ON CONFLICT(sku) DO UPDATE SET
    product_name = excluded.product_name,
    unit_price_vnd = excluded.unit_price_vnd;
~~~

**`WHERE TRUE`** in SQLite's `INSERT ... SELECT` avoids a parser ambiguity between `JOIN ... ON` and `ON CONFLICT` when `SELECT` has no `WHERE` clause. This is a dialect quirk—no need to add `WHERE TRUE` in PostgreSQL.

### 26.5. Oracle Database

Oracle commonly uses **`MERGE`** to synchronize source rows with a target table using `WHEN MATCHED` and `WHEN NOT MATCHED` branches. Pattern:

~~~sql
-- Illustrative Oracle snippet with two hypothetical tables:
MERGE INTO products p
USING accepted_products s
ON (p.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET p.product_name = s.product_name,
               p.unit_price_vnd = s.unit_price_vnd
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price_vnd)
    VALUES (s.sku, s.product_name, s.unit_price_vnd);
~~~

Source **`accepted_products`** must have at most one row per SKU (or matching key) to avoid non-deterministic updates or errors. Oracle's global/private temporary tables and commit semantics differ from PostgreSQL; consult your exact version documentation when implementing.

**Regardless of dialect, the design questions remain identical:** which batch, which row, what error, who approved it, what is written, in which transaction, and how completion is verified.

## 27. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Loading CSV directly into main tables | One bad row aborts load or publishes unapproved changes | Use raw staging |
| Casting before classifying | `'abc'` crashes the entire query | Validate format before `CAST` |
| Normalizing after duplicate checks | Misses `'P-101'` vs. `' p-101 '` | Normalize prior to counting duplicates |
| Treating `TEXT` staging as valid data | Invalid prices, flags, or categories remain | Separate staging from validated rows |
| Relying solely on target `FOREIGN KEY` at publish | Hard to report per-row errors upfront | Validate references upfront + keep target FK |
| Omitting `batch_id`/`row_no` | Cannot trace which source line failed | Key every row by batch and line number |
| Picking an arbitrary row on duplicate | May apply the wrong partner price | Define an explicit duplicate policy |
| Relying on `ON CONFLICT` to handle intra-batch duplicates | Fails when updating the same target row twice | Ensure at most one source row per key |
| Labeling a partial import “batch succeeded” | Misleading status and reconciliation | Report accepted/rejected counts and policy |
| Updating `PUBLISHED` status in a separate transaction | Target data and batch status drift out of sync | Write target, audit, and status in one transaction |
| Silently editing raw rows after approving a snapshot | Published data no longer matches approved data | Version/checksum, lock contents, revalidate |
| Retrying when unsure whether `COMMIT` succeeded | Repeats side effects | Re-read batch status and use idempotency keys |
| Using `TEMP` tables for multi-session approvals | Reviewers cannot see uploader's temp tables | Use persistent staging tables |
| Two workers publishing the same batch concurrently | Duplicate work or racing overwrites | Lock batch and re-check status |
| Two batches updating the same SKU in arbitrary order | Final price depends on worker timing | Enforce version/effective-date rules |
| Accepting order items line-by-line | Parent orders can end up missing lines | Align atomicity unit with business entity |
| Deleting staging immediately on publish | Cannot investigate rejected rows | Maintain audit logs and retention policy |
| Assuming `COPY` validates business rules | `COPY` only checks structural/column types | Run normalization, validation, and approval separately |
| Adding a redundant index matching `PRIMARY KEY` | Wastes storage and slows writes | Inspect existing indexes first |
| Ignoring source row-count checks | Missing rows go unnoticed | Reconcile `expected_rows` vs. `actual_rows` |

## 28. Practice Exercises

The exercises below use the **`demo_*`** temporary tables from Section 4. If you already published batch A, use a new `batch_id` for new runs; never silently modify an already `PUBLISHED` batch.

1. Identify which columns in **`demo_product_stage`** are kept as `TEXT` and explain why `NUMERIC`/`BOOLEAN` are not used upfront.
2. List all 10 raw rows of `CAT-2026-09-A` ordered by `row_no`. Which row has a non-numeric price?
3. Write a `SELECT` normalizing SKU via `UPPER(BTRIM())` and `NULLIF()`. What are the normalized SKUs for rows 2 and 4?
4. Write a `CASE` expression converting `raw_active` into `BOOLEAN` for accepted values. What result does row 9 receive?
5. Write a `CASE` that only `CAST`s price when regex validation passes. Distinguish `INVALID_PRICE` from `NON_POSITIVE_PRICE`.
6. Use `COUNT(*) OVER (PARTITION BY batch_id, sku)` to find duplicate SKUs in the batch. Why must you use normalized SKUs?
7. Check each row's `category_code` against `demo_categories` using `EXISTS`/`NOT EXISTS`. Why is row 5 rejected?
8. Build the review table using the `normalized`, `parsed`, `counted`, and validation CTEs. Verify 10 total rows, 3 valid rows, and 7 error rows.
9. `GROUP BY error_code` to count rows per error type. Which error appears twice?
10. `JOIN` the review table with the raw table on `(batch_id, row_no)` to output `row_no`, `raw_unit_price`, normalized `sku`, and `error_code` for failed rows.
11. Write a preview query predicting `INSERT`/`UPDATE`/`UNCHANGED` actions comparing valid rows against the target table. Why does `P-107` show `UPDATE` prior to publishing?
12. Simulate an approver accepting the `PARTIAL` policy: transition the batch from `STAGED` to `APPROVED` without touching `demo_products` yet.
13. Write a single transaction recording rejections, upserting valid rows, and setting status to `PUBLISHED`. Verify 2 new SKUs, 1 updated SKU, and 7 rejections.
14. After publishing, query `P-107` to confirm its new name, price, and `active_flag`. Why is `P-101` absent?
15. Retry publishing after the batch is already `PUBLISHED`. Explain why it must be blocked by batch status rather than relying solely on `ON CONFLICT`.
16. If `import_policy` changed from `PARTIAL` to `STRICT` before approval, could batch A be published? Why or why not?
17. Create batch B containing only three valid rows. Design a check verifying **`expected_rows = actual_rows`** before approval.
18. Add two rows with the same `sku` but different prices in batch B. Write a query using `ROW_NUMBER` to pick the last row, then discuss whether business rules truly permit that behavior.
19. Suppose two batches concurrently update `P-107` with different prices. Propose one way to ensure the newer source version wins.
20. Explain why `CREATE TEMP TABLE` fails when the CSV uploader and human approver operate on separate connections hours apart.
21. Write a `psql` `\copy` example loading raw columns; explain whether the file path is read from the client or the database server.
22. Design an `import_audit` table containing `batch_id`, `source_checksum`, `approved_by`, `approved_at`, `published_at`, and row counts. Which column(s) need unique constraints?
23. Suppose a source contains an invalid calendar date `2026-02-31`. Why is a date-format regex insufficient for safe `CAST`ing?
24. Given `orders` and `order_items` files, recommend **per-order** vs. **per-line** acceptance granularity; explain the impact if one item has an invalid SKU.
25. Pick an `UPSERT` pattern from MySQL, SQL Server, SQLite, or Oracle and note how it differs from PostgreSQL's `ON CONFLICT`.
26. List three risks if `COMMIT` succeeds on the server while the client loses connection before receiving the response, and explain how `batch_id`/status handles retries.

### Self-Check Questions

**Question 1.** Is a row sitting in staging considered a valid product ready for business use?

**Answer:** **No.** Staging only confirms the data was received. It must still be normalized, validated, and approved before entering target tables.

**Question 2.** Why store `raw_unit_price` as `TEXT`?

**Answer:** So malformed prices like `'abc'` can be captured, investigated, and flagged per row instead of letting a `NUMERIC` cast crash the entire read or load before producing a report.

**Question 3.** If two rows normalize to the same SKU with different prices, does `ON CONFLICT` automatically pick the right price?

**Answer:** **No.** You need an explicit intra-batch deduplication rule. In fact, a PostgreSQL `UPSERT` will throw an error if the same target row is affected twice in one statement.

**Question 4.** Can you approve data simply by running `COMMIT`?

**Answer:** **No.** `COMMIT` is a database transaction operation. Approval is a governance/authorization decision that must be controlled separately and completed prior to publishing.

**Question 5.** If a batch requires `STRICT` mode and one row has an error, may the remaining valid rows be applied?

**Answer:** **No.** A `STRICT` policy requires the entire batch to pass validation before anything is published.

**Question 6.** A batch is already `PUBLISHED`, the client disconnects, and retries. Is `PRIMARY KEY(sku)` alone enough to prevent unintended side effects?

**Answer:** **No.** You must check `batch_id`/status, audit state, transactions, and related side effects—never rely solely on the product key.

**Question 7.** Why does the target table still need `FOREIGN KEY`/`CHECK` constraints if staging already validated everything?

**Answer:** Because pre-validation can have bugs, be bypassed, or become stale due to concurrent data changes. Target constraints enforce integrity at write time.

**Question 8.** Why can the number of valid rows differ from the number of newly inserted rows?

**Answer:** Valid rows may update existing SKUs or produce no change if target columns already match. For example, batch A had 3 valid rows yet inserted only 2 new SKUs and updated 1 existing SKU.

**Question 9.** When importing `orders` and `order_items`, is per-line partial acceptance always appropriate?

**Answer:** **No.** It can leave orders missing items. Choose acceptance granularity around the whole order or consistent business unit.

## 29. Key Takeaways

**Loading data through staging tables before confirmation** keeps a clean boundary between **untrusted input** and **published business tables**:

~~~text
Ingest raw → Normalize → Validate → Preview → Approve
                                                 |
                                                 v
                            BEGIN → INSERT/UPSERT + audit
                                                 |
                                                 v
                                    COMMIT → PUBLISHED
~~~

**Staging does not replace target table constraints**, and **`COMMIT` does not replace business approval**. A safe import pipeline requires batch locking, source line numbers, rejection reasons, explicit `STRICT`/`PARTIAL` policies, intra-batch duplicate prevention, a single transaction covering all related writes, and controlled retry handling.

In PostgreSQL, the standard toolkit includes **`CREATE TEMP/CREATE TABLE` staging**, **`COPY` or `INSERT`**, **conditional `WITH/CASE/CAST`**, **`INSERT ... SELECT`**, **`ON CONFLICT`**, **`BEGIN/COMMIT/ROLLBACK`**, and **`PRIMARY KEY`/`FOREIGN KEY`/`CHECK`** constraints. For multi-user workflows or pipelines spanning separate connections, use **persistent staging and audit tables**, record the version/checksum of approved data, and never publish from a stale or altered snapshot.

The goal is not merely “how many rows were loaded,” but **knowing exactly which rows were accepted, why others were rejected, who authorized the changes, and what state the system published consistently**.

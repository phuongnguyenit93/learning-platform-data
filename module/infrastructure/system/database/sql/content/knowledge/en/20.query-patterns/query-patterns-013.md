# Detecting Missing, Duplicate, and Anomalous Data with SQL

A report can be syntactically valid and run cleanly yet still produce wrong answers because of **poor input data quality**. For instance: blank customer codes, duplicate order imports, payment records referencing nonexistent orders, negative amounts, or `PAID` orders whose captured payment falls short. These defects don't always show up in a routine `SELECT`.

In practice, database engineers need **data quality check query patterns** (*data quality checks*) that are readable, adaptable, and repeatable. They generally fall into three categories:

1. **Missing data**: required columns that are `NULL` or blank; missing matching rows in related tables; missing expected events.
2. **Duplicate data**: multiple rows sharing a business key, identical values after normalization, or the same event recorded more than once.
3. **Anomalous data**: out-of-range values, business rule violations, cross-source discrepancies, or statistical outliers.

Not every flag proves a record is corrupt. A 5-million order might be genuine; a day with zero orders might be a holiday; two people sharing an email might share a family account. Thus these queries aim to **surface and classify cases for review**, never to blindly mutate or delete rows simply because they stand out.

This lesson focuses on practical SQL quality-check patterns, using **PostgreSQL** for primary examples. Features like `FILTER`, `generate_series`, `PERCENTILE_CONT`, `BTRIM`, or `IS DISTINCT FROM` vary by engine; dialect adaptation notes appear near the end.

## 1. Start from Data Quality Rules, Not from Queries

“Missing,” “duplicate,” and “anomalous” only make sense when you know the **expected data contract**.

Suppose an order system defines:

| Rule Code | Business Rule | Detection Category |
|---|---|---|
| `CUS_REQUIRED_CODE` | Customer must have a non-`NULL`, non-whitespace code | Missing |
| `CUS_REQUIRED_NAME` | Customer must have a non-empty name after trimming | Missing |
| `CUS_EMAIL_REQUIRED` | Customer email must contain a usable value | Missing |
| `CUS_CODE_UNIQUE` | One customer code must not map to multiple source customer rows | Duplicate |
| `CUS_EMAIL_UNIQUE` | Normalized email is expected to be unique in this dataset | Conditional duplicate |
| `ORD_REF_REQUIRED` | Every order must have an `order_ref` | Missing |
| `ORD_REF_UNIQUE` | Each business order reference represents one order | Duplicate |
| `ORD_CUSTOMER_EXISTS` | Order's customer code must point to an existing customer | Missing relationship |
| `ORD_AMOUNT_NONNEGATIVE` | Order amount cannot be negative | Anomaly |
| `ORD_PAID_AMOUNT` | A `PAID` order must have a known amount > 0 in this example | Business anomaly |
| `ORD_STATUS_ALLOWED` | Status must belong to `NEW`, `PAID`, `CANCELLED` | Anomaly |
| `PAY_ORDER_EXISTS` | Payment must reference an existing order reference | Missing relationship |
| `PAY_PAID_RECONCILED` | Total `CAPTURED` payments for a `PAID` order must equal order amount | Reconciliation |

**Note:** these rules are **illustrative assumptions for our practice dataset**, not universal requirements. A real business might allow shared emails or zero-dollar promotional `PAID` orders. Always confirm rules with data owners in production.

### 1.1. Distinguishing Definite Errors from Cases Needing Review

A useful taxonomy:

- **Structural errors**: required key is `NULL`; business key duplicates when uniqueness is required.
- **Relational errors**: an order references a customer absent from a validated customer directory.
- **Business errors**: an order is `PAID`, yet captured payment fails settlement rules.
- **Statistical alerts**: amounts far larger than typical orders, or sudden event-rate swings.

The first two usually have crisp deterministic checks. For statistical anomalies, SQL typically produces a **candidate list** requiring domain review.

## 2. Sample Dataset: Three Staging Tables with Intentional Defects

We create three tables: `customers_stage`, `orders_stage`, `payments_stage`. The `stage` suffix highlights **raw/staging ingestion**: fields may be missing or malformed before cleaning and loading into core business tables.

Run these in a dedicated **practice database**, never against production data. Examples use PostgreSQL.

### 2.1. Creating the Tables

```sql
CREATE TABLE customers_stage (
    customer_row_id INTEGER PRIMARY KEY,
    customer_code TEXT,
    full_name TEXT,
    email TEXT,
    created_on DATE
);

CREATE TABLE orders_stage (
    raw_id INTEGER PRIMARY KEY,
    order_ref TEXT,
    customer_code TEXT,
    ordered_on DATE,
    status TEXT,
    amount NUMERIC(12, 2),
    loaded_at TIMESTAMP NOT NULL
);

CREATE TABLE payments_stage (
    payment_id INTEGER PRIMARY KEY,
    order_ref TEXT,
    payment_status TEXT,
    amount NUMERIC(12, 2)
);
```

This design **intentionally omits `NOT NULL`, `UNIQUE`, and foreign keys** on business columns in staging so defective rows can load and be inspected. In clean production tables, many Section 1 rules should be **enforced directly as database constraints** where feasible. Validation queries do not replace constraints when a rule belongs in the schema itself.

`customer_row_id`, `raw_id`, and `payment_id` are **technical row IDs** identifying each staging record even when business keys are duplicated or missing. They are not application customer or order IDs.

### 2.2. Loading Customers

```sql
INSERT INTO customers_stage
    (customer_row_id, customer_code, full_name, email, created_on)
VALUES
    (1,  'C001', 'An',              'An@Example.com',           DATE '2025-03-01'),
    (2,  'C002', 'Binh',            'binh@example.com',         DATE '2025-03-02'),
    (3,  'C003', 'Chi',             'chi@example.com',          DATE '2025-03-03'),
    (4,  'C004', '  Dung  ',        NULL,                       DATE '2025-03-04'),
    (5,  'C005', 'Em',              ' em@example.com ',         DATE '2025-03-05'),
    (6,  'C006', 'Giang',           'AN@example.com',           DATE '2025-03-06'),
    (7,  'C007', 'Ha',              '   ',                      DATE '2025-03-07'),
    (8,  'C002', 'Binh (reimport)', 'binh-new@example.com',     DATE '2025-03-02'),
    (9,  NULL,   'Unknown',         'unknown@example.com',      DATE '2025-03-08'),
    (10, 'C008', '   ',             'khoa@example.com',         DATE '2025-03-09');
```

Planted defects:

- Row **9** is missing `customer_code`.
- Row **10** has `full_name` containing only spaces.
- Row **4** has `email = NULL`; row **7** has spaces-only email.
- Rows **2 and 8** share `customer_code = 'C002'`.
- Rows **1 and 6** differ in case yet match under normalization `LOWER(BTRIM(email))`.
- Row **5** has leading/trailing spaces in `email`.

### 2.3. Loading Orders

```sql
INSERT INTO orders_stage
    (raw_id, order_ref, customer_code, ordered_on, status, amount, loaded_at)
VALUES
    (101, 'O001', 'C001', DATE '2025-03-01', 'PAID',      120.00, TIMESTAMP '2025-03-02 08:00:00'),
    (102, 'O002', 'C002', DATE '2025-03-02', 'NEW',        80.00, TIMESTAMP '2025-03-03 08:00:00'),
    (103, 'O003', 'C003', DATE '2025-03-03', 'PAID',      200.00, TIMESTAMP '2025-03-04 08:00:00'),
    (104, 'O003', 'C003', DATE '2025-03-03', 'PAID',      200.00, TIMESTAMP '2025-03-05 08:00:00'),
    (105, 'O004', 'C404', DATE '2025-03-04', 'PAID',      150.00, TIMESTAMP '2025-03-05 08:00:00'),
    (106, 'O005', 'C004', DATE '2025-03-05', 'PAID',        NULL, TIMESTAMP '2025-03-06 08:00:00'),
    (107, 'O006', 'C005', DATE '2025-03-06', 'NEW',       -20.00, TIMESTAMP '2025-03-07 08:00:00'),
    (108, 'O007', NULL,   DATE '2025-03-07', 'CANCELLED',   0.00, TIMESTAMP '2025-03-08 08:00:00'),
    (109, 'O008', 'C006', DATE '2025-03-08', 'PAID',     5000.00, TIMESTAMP '2025-03-09 08:00:00'),
    (110, 'O009', 'C007', DATE '2025-03-09', 'PAID',       75.00, TIMESTAMP '2025-03-10 08:00:00'),
    (111, 'O010', 'C002', DATE '2025-03-10', 'PAID',        0.00, TIMESTAMP '2025-03-11 08:00:00'),
    (112, NULL,   'C003', DATE '2025-03-11', 'NEW',        30.00, TIMESTAMP '2025-03-12 08:00:00'),
    (113, 'O011', 'C008', DATE '2025-04-05', 'NEW',        40.00, TIMESTAMP '2025-03-12 08:00:00'),
    (114, 'O012', 'C003', DATE '2025-03-12', 'UNKNOWN',    20.00, TIMESTAMP '2025-03-13 08:00:00');
```

There are **14 staging rows** yet only **12 distinct non-`NULL` `order_ref`s** (`O001` through `O012`). Rows 103 and 104 share `O003`; row 112 has `NULL` `order_ref`. Key issues:

- `O003` was imported twice despite order references needing uniqueness.
- `O004` references `C404`, missing from `customers_stage`.
- `O005` is `PAID` with missing `amount`.
- `O006` has a negative amount.
- `O007` is missing `customer_code`.
- `O008` has amount 5,000, an extreme outlier relative to the rest.
- `O010` is `PAID` with amount 0, violating our illustrative rule.
- Row 112 lacks `order_ref`.
- `O011` has `ordered_on = 2025-04-05`, a future date when evaluated “as of” `2025-03-15`.
- `O012` has unrecognized status `UNKNOWN`.

### 2.4. Loading Payments

```sql
INSERT INTO payments_stage
    (payment_id, order_ref, payment_status, amount)
VALUES
    (201, 'O001', 'CAPTURED', 120.00),
    (202, 'O002', 'PENDING',   80.00),
    (203, 'O003', 'CAPTURED', 200.00),
    (204, 'O004', 'CAPTURED', 150.00),
    (205, 'O005', 'CAPTURED',  60.00),
    (206, 'O008', 'CAPTURED',1000.00),
    (207, 'O009', 'CAPTURED',  75.00),
    (208, 'O010', 'CAPTURED',   0.00),
    (209, 'O999', 'CAPTURED',  20.00),
    (210, 'O003', 'FAILED',   200.00);
```

In this data:

- Payment **209** references `O999`, absent from orders.
- `O008` shows `CAPTURED = 1,000`, yet order `amount = 5,000` with `status = 'PAID'`.
- `O003` has one `CAPTURED` payment of 200 and one `FAILED` payment of 200; **do not** include failed payments in collected totals.
- `O002` is still `PENDING`, not `CAPTURED`.

### 2.5. Why Keep Raw Ingestion Metadata?

In real pipelines, staging tables store **row IDs, load timestamps, file names, source systems, and batch IDs**. These enable exact root-cause tracing. Running `DISTINCT` or deleting duplicates during initial ingestion destroys evidence of why duplication happened.

Here, `raw_id` and `loaded_at` distinguish the two `O003` loads. **Do not update or delete defective rows while reading this lesson**; our queries focus on `SELECT`-based detection.

## 3. Pattern 1 — Detecting NULLs, Empty Strings, and Whitespace

### 3.1. IS NULL: Finding Truly Missing Values

```sql
SELECT customer_row_id, customer_code, full_name, email
FROM customers_stage
WHERE customer_code IS NULL
   OR full_name IS NULL
   OR email IS NULL
ORDER BY customer_row_id;
```

Output includes **row 4** (`email IS NULL`) and **row 9** (`customer_code IS NULL`). Row 7 (spaces-only email) and row 10 (spaces-only name) **escape this check**, because whitespace is still a string, not SQL `NULL`.

Never write:

```sql
-- Wrong:
WHERE email = NULL

-- Wrong:
WHERE email <> NULL
```

In standard SQL, comparing to `NULL` via `=` or `<>` returns `UNKNOWN`. Always use `IS NULL` and `IS NOT NULL`.

### 3.2. NULLIF + BTRIM: Treating Whitespace-Only Strings as Missing

In PostgreSQL, `BTRIM(text)` strips ordinary spaces from both ends; `NULLIF(x, '')` turns an empty string into `NULL`:

```sql
SELECT customer_row_id, customer_code, full_name, email
FROM customers_stage
WHERE NULLIF(BTRIM(email), '') IS NULL
ORDER BY customer_row_id;
```

Output: **rows 4 and 7**.

Explanation:

- Row 4: `email` is `NULL`, so the normalized expression remains `NULL`.
- Row 7: `'   '` becomes `''` after `BTRIM`, and `NULLIF('', '')` returns `NULL`.
- Row 5: `' em@example.com '` becomes `'em@example.com'`, not flagged as missing.

Similarly for names:

```sql
SELECT customer_row_id, full_name
FROM customers_stage
WHERE NULLIF(BTRIM(full_name), '') IS NULL
ORDER BY customer_row_id;
-- Row 10
```

And customer codes:

```sql
SELECT customer_row_id
FROM customers_stage
WHERE NULLIF(BTRIM(customer_code), '') IS NULL;
-- Row 9
```

**Check limitation:** `BTRIM` trims standard spaces by default, not necessarily every Unicode whitespace character (tabs, non-breaking spaces, zero-width spaces). If incoming data contains those, normalize appropriately for your source, encoding, and DBMS rather than assuming default `BTRIM` strips all invisible characters.

### 3.3. Counting Missingness Rates per Column

A quality report often needs both **counts** and **percentages**:

```sql
SELECT
    COUNT(*) AS total_customers,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_code), '') IS NULL
    ) AS missing_customer_code,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(full_name), '') IS NULL
    ) AS missing_name,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(email), '') IS NULL
    ) AS missing_email,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NULL
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS missing_email_pct
FROM customers_stage;
```

Result:

| total_customers | missing_customer_code | missing_name | missing_email | missing_email_pct |
|---:|---:|---:|---:|---:|
| 10 | 1 | 1 | 2 | 20.00 |

PostgreSQL's `FILTER (WHERE ...)` scopes conditions to each individual aggregate. `NULLIF(COUNT(*), 0)` avoids division by zero on empty tables, returning `NULL` to indicate **insufficient sample**, rather than assuming 0%.

If your DBMS lacks `FILTER`, write:

```sql
SUM(
    CASE WHEN NULLIF(TRIM(email), '') IS NULL
         THEN 1 ELSE 0 END
) AS missing_email
```

inside an equivalent aggregate `SELECT`.

### 3.4. Is a Missing Value Always an Error?

`NULL` can mean uncollected, inapplicable, unknown, or intentionally redacted. Someone lacking a secondary phone number is not a data quality error. Only enforce **required** when you know the column's rule at that record's lifecycle state.

For example, if `CANCELLED` orders may omit `customer_code`, encode the exception explicitly:

```sql
SELECT raw_id, order_ref, customer_code, status
FROM orders_stage
WHERE status <> 'CANCELLED'
  AND NULLIF(BTRIM(customer_code), '') IS NULL;
```

On our sample data, `O007` is `CANCELLED`, so it does not trigger this **exception-aware missingness** check. Conversely, if every order requires a customer code, run the **unconditional** check:

```sql
SELECT raw_id, order_ref
FROM orders_stage
WHERE NULLIF(BTRIM(customer_code), '') IS NULL;
-- raw_id 108, order_ref O007
```

Both answers are valid—for **two different business rules**.

## 4. Pattern 2 — Detecting Missing Related Rows

A record can have non-null fields yet **reference a nonexistent record**. That signals broken referential integrity or incomplete source loads.

### 4.1. NOT EXISTS to Find Orders with Unmatched Customer Codes

```sql
SELECT o.raw_id, o.order_ref, o.customer_code
FROM orders_stage AS o
WHERE o.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers_stage AS c
      WHERE c.customer_code = o.customer_code
  )
ORDER BY o.raw_id;
```

Output: **raw_id 105, order O004, code C404**.

The subquery is **correlated** via `c.customer_code = o.customer_code`: each order checks whether any customer shares that code. `NOT EXISTS` returns `TRUE` when none match.

`o.customer_code IS NOT NULL` separates **missing key values** from **populated keys with no matching target**. Omitting it would also flag orders with `customer_code = NULL`, because `NULL = c.customer_code` never evaluates to `TRUE`.

**Note on duplicate parent keys:** `C002` appears twice in `customers_stage`. `NOT EXISTS` still asks “does at least one customer exist?”, so it never multiplies order rows. However, finding **one or more** matches doesn't make the relationship healthy if customer codes must be unique—check key uniqueness separately.

### 4.2. LEFT JOIN ... IS NULL

Equivalent query:

```sql
SELECT o.raw_id, o.order_ref, o.customer_code
FROM orders_stage AS o
LEFT JOIN customers_stage AS c
    ON c.customer_code = o.customer_code
WHERE o.customer_code IS NOT NULL
  AND c.customer_row_id IS NULL
ORDER BY o.raw_id;
```

`c.customer_row_id` is a non-`NULL` primary key. When `LEFT JOIN` finds no matching customer, SQL pads all `c` columns with `NULL`, so `c.customer_row_id IS NULL` proves **no customer row matched**.

Never test a **nullable** right-table column like `c.email IS NULL` to detect missing joins. Customer `C004` exists yet has `email = NULL`; testing `c.email IS NULL` would falsely flag order `O005` as orphaned.

### 4.3. Finding Orphaned Payments Without Orders

```sql
SELECT p.payment_id, p.order_ref, p.payment_status, p.amount
FROM payments_stage AS p
WHERE p.order_ref IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders_stage AS o
      WHERE o.order_ref = p.order_ref
  )
ORDER BY p.payment_id;
```

Output: **payment_id 209, order_ref O999**.

Although `orders_stage` has duplicate `O003`, `NOT EXISTS` only cares whether at least one row exists. In production, establish **which table is the authoritative reference**. If orders sync on a lag behind payments, an unmatched payment might reflect **sync skew** rather than corruption.

### 4.4. Finding Parent Records Without Child Rows

Sometimes “missing” means **no activity yet**, not a broken key:

```sql
SELECT c.customer_row_id, c.customer_code, c.full_name
FROM customers_stage AS c
WHERE c.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders_stage AS o
      WHERE o.customer_code = c.customer_code
  )
ORDER BY c.customer_row_id;
```

Here, every non-`NULL` code from `C001` to `C008` has at least one matching order, returning **0 rows**. That doesn't guarantee every customer actually ordered if duplicates and blank codes still pollute staging. Row 9 is excluded for lacking a code so two distinct defect types aren't mixed.

Having **zero orders** is only a defect if business rules require an order in that window. For newly registered users, zero orders is expected.

## 5. Pattern 3 — Detecting Duplicate Order or Customer Keys

### 5.1. GROUP BY ... HAVING COUNT(*) > 1

To find reused business keys:

```sql
SELECT
    order_ref,
    COUNT(*) AS row_count,
    MIN(raw_id) AS first_raw_id,
    MAX(raw_id) AS last_raw_id
FROM orders_stage
WHERE order_ref IS NOT NULL
GROUP BY order_ref
HAVING COUNT(*) > 1
ORDER BY row_count DESC, order_ref;
```

Result:

| order_ref | row_count | first_raw_id | last_raw_id |
|---|---:|---:|---:|
| O003 | 2 | 103 | 104 |

`WHERE order_ref IS NOT NULL` is critical: if multiple orders lack a reference, `GROUP BY` groups every `NULL` together. Multiple missing keys don't automatically mean **the same order was imported twice**—report missing keys separately.

Finding duplicate customer codes:

```sql
SELECT customer_code, COUNT(*) AS row_count
FROM customers_stage
WHERE NULLIF(BTRIM(customer_code), '') IS NOT NULL
GROUP BY customer_code
HAVING COUNT(*) > 1
ORDER BY customer_code;
```

Output: **`C002` has 2 rows**.

### 5.2. Inspecting Full Details of Duplicate Rows

`GROUP BY` shows which keys repeat and how often, not the differing row payloads. Join back to the duplicated key list:

```sql
WITH duplicated_refs AS (
    SELECT order_ref
    FROM orders_stage
    WHERE order_ref IS NOT NULL
    GROUP BY order_ref
    HAVING COUNT(*) > 1
)
SELECT
    o.raw_id,
    o.order_ref,
    o.customer_code,
    o.ordered_on,
    o.status,
    o.amount,
    o.loaded_at
FROM orders_stage AS o
JOIN duplicated_refs AS d
    ON d.order_ref = o.order_ref
ORDER BY o.order_ref, o.loaded_at, o.raw_id;
```

Output shows **rows 103 and 104** for `O003` with identical business values yet different `raw_id` and `loaded_at`—strong evidence of a **duplicate load**.

### 5.3. Duplicate Key vs. Duplicate Payload

Distinguish two cases:

- **Duplicate business key**: two rows share `order_ref` while differing in `amount`, `status`, or date—possibly an input bug or two versions of the same order.
- **Duplicate payload**: two rows match across all business columns despite differing `raw_id`s—likely a replayed event.

Checking payload duplicates across five business columns:

```sql
SELECT
    order_ref,
    customer_code,
    ordered_on,
    status,
    amount,
    COUNT(*) AS copies
FROM orders_stage
GROUP BY
    order_ref,
    customer_code,
    ordered_on,
    status,
    amount
HAVING COUNT(*) > 1
ORDER BY copies DESC, order_ref;
```

Result includes **`O003, C003, 2025-03-03, PAID, 200.00` with 2 copies**. Two rows have distinct `raw_id`s yet identical business attributes.

**Reminder on `NULL`s:** `GROUP BY` groups equal-position `NULL`s together. Two orders lacking `order_ref` that match on all remaining columns will be grouped as payload duplicates; treat them as **candidates** for review, not automatic proof of one identical transaction.

### 5.4. Using Window Functions to Flag Rows Inline

`COUNT(*) OVER (PARTITION BY order_ref)` attaches group frequency directly to each row:

```sql
SELECT
    raw_id,
    order_ref,
    loaded_at,
    COUNT(*) OVER (
        PARTITION BY order_ref
    ) AS copies_of_ref
FROM orders_stage
WHERE order_ref IS NOT NULL
ORDER BY order_ref, loaded_at, raw_id;
```

Both `O003` rows get `copies_of_ref = 2`. Advantage: you **keep full row detail** without joining back after `GROUP BY`.

To keep only duplicated rows, filter in an **outer query**:

```sql
WITH marked AS (
    SELECT
        raw_id,
        order_ref,
        loaded_at,
        COUNT(*) OVER (
            PARTITION BY order_ref
        ) AS copies_of_ref
    FROM orders_stage
    WHERE order_ref IS NOT NULL
)
SELECT *
FROM marked
WHERE copies_of_ref > 1
ORDER BY order_ref, loaded_at, raw_id;
```

You cannot write `WHERE COUNT(*) OVER (...) > 1` directly at the same query level in PostgreSQL because window functions are disallowed in `WHERE`.

## 6. Pattern 4 — Normalized Duplicates: Casing, Spaces, and Formatting

Not all duplicates are byte-for-byte identical.

For instance, `'An@Example.com'` and `'AN@example.com'` differ under case-sensitive comparison; `' em@example.com '` and `'em@example.com'` differ by surrounding spaces. If business rules require **unique emails after normalization**, apply one consistent normalization expression.

### 6.1. Building a Normalized Email Key

```sql
SELECT
    customer_row_id,
    email,
    NULLIF(LOWER(BTRIM(email)), '') AS normalized_email
FROM customers_stage
ORDER BY customer_row_id;
```

Examples:

| customer_row_id | original email | normalized_email |
|---:|---|---|
| 1 | An@Example.com | an@example.com |
| 5 | `' em@example.com '` | em@example.com |
| 6 | AN@example.com | an@example.com |
| 7 | `'   '` | `NULL` |

`LOWER` and `BTRIM` are **simplified rules for illustration**. Real email canonicalization involves internationalized domains, Unicode, local-part case rules, provider-specific dot/plus addressing, and shared accounts. Never merge or delete accounts automatically based solely on `LOWER` email matches.

### 6.2. Finding Duplicate Normalized Emails

```sql
WITH normalized AS (
    SELECT
        customer_row_id,
        NULLIF(LOWER(BTRIM(email)), '') AS normalized_email
    FROM customers_stage
)
SELECT
    normalized_email,
    COUNT(*) AS copies,
    ARRAY_AGG(customer_row_id ORDER BY customer_row_id) AS source_rows
FROM normalized
WHERE normalized_email IS NOT NULL
GROUP BY normalized_email
HAVING COUNT(*) > 1
ORDER BY normalized_email;
```

Output: **`an@example.com` has 2 records, `source_rows = {1,6}`**.

`ARRAY_AGG` is PostgreSQL array aggregation. On engines without it, return email and copy count, then join back to list IDs.

**Separate the two rules:** a `NULL`/blank email is **missing**, not a “duplicate” matching every other `NULL` email. Hence the query filters out `normalized_email IS NULL` before counting duplicates.

### 6.3. Lock Down Normalization Rules

A common pattern is:

```sql
NULLIF(LOWER(BTRIM(customer_code)), '')
```

However, if customer codes are **case-sensitive** by business policy, `'Ab01'` and `'AB01'` are distinct codes. Over-aggressive normalization invents false duplicates. Stripping all spaces, removing accents, or stripping punctuation all require explicit business approval.

In quality reports, display **original and normalized values** side by side so reviewers know why two records collapsed together.

## 7. Pattern 5 — Selecting a Canonical Row from Duplicates

**Detecting duplicates** does not mean **deleting rows**. In versioned ingestion pipelines, two rows sharing an order key may hold different statuses, and the newest load isn't always the business-correct record.

If the policy explicitly states: “for each `order_ref`, keep the latest loaded version; break timestamp ties by highest `raw_id`”, use `ROW_NUMBER`.

### 7.1. Creating a Canonical Order Set Without Modifying Staging

```sql
WITH ranked_orders AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY o.order_ref
            ORDER BY o.loaded_at DESC, o.raw_id DESC
        ) AS rn
    FROM orders_stage AS o
    WHERE o.order_ref IS NOT NULL
)
SELECT
    raw_id,
    order_ref,
    customer_code,
    ordered_on,
    status,
    amount,
    loaded_at
FROM ranked_orders
WHERE rn = 1
ORDER BY order_ref;
```

Output keeps **raw_id 104** as canonical for `O003` because its `loaded_at` is newer than 103. All single-row keys stay intact. The canonical set has **12 rows**, at most one per non-`NULL` `order_ref`.

Row 112 (missing `order_ref`) is **excluded for separate handling**. Omitting `WHERE o.order_ref IS NOT NULL` puts all unkeyed rows into one shared `NULL` partition; `ROW_NUMBER = 1` would keep one arbitrary unkeyed row and silently drop the rest.

### 7.2. Why Is a Tie-Breaker Necessary?

If two versions of the same `order_ref` share identical `loaded_at`:

```sql
ORDER BY loaded_at DESC
```

does not deterministically pick which row gets `rn = 1`. Adding `raw_id DESC`—the unique technical key—makes selection deterministic.

Still, **“most recently loaded” isn't always “most accurate”**: an older backfill batch can arrive after corrected records. Versioned systems often need `source_version`, `effective_at`, source priority, or confirmation status to pick the true record.

### 7.3. DISTINCT Cannot Pick the Right Version

`SELECT DISTINCT order_ref, amount, status FROM orders_stage` removes only rows **matching across every selected column**. Two versions with different amounts stay as two rows; `SELECT DISTINCT order_ref` drops the payload columns needed for reconciliation. When you need **one complete row by priority**, use `ROW_NUMBER` with explicit ordering or PostgreSQL `DISTINCT ON` with matching `ORDER BY`.

### 7.4. Never Rush to DELETE Duplicates

Even though `O003` appears twice in staging, before running `DELETE`:

- Verify the **business key** and valid exceptions.
- Preserve provenance, batch IDs, and why the surviving row won.
- Check whether downstream tables reference `raw_id`.
- Account for concurrency and transactions.
- Distinguish **duplicate records** from **legitimate repeat events**; two payments of the same amount aren't automatically duplicates.

This lesson demonstrates **canonical-row selection queries** only, without deleting staging rows.

## 8. Pattern 6 — Detecting Out-of-Domain Values

These rules translate cleanly into `CHECK` constraints in production tables, yet still need checks during staging ingestion.

### 8.1. Negative, Zero, or Unknown Amounts

Under our rules, orders cannot have negative amounts:

```sql
SELECT raw_id, order_ref, amount
FROM orders_stage
WHERE amount < 0
ORDER BY raw_id;
-- raw_id 107, O006, amount = -20
```

However, `WHERE amount < 0` **misses `NULL`**, because `NULL < 0` evaluates to `UNKNOWN`. When amount is required:

```sql
SELECT raw_id, order_ref, status, amount
FROM orders_stage
WHERE amount IS NULL
   OR amount < 0
ORDER BY raw_id;
-- O005 (NULL), O006 (-20)
```

For `PAID` orders, our example requires amount **strictly greater than 0**:

```sql
SELECT raw_id, order_ref, status, amount
FROM orders_stage
WHERE status = 'PAID'
  AND (
      amount IS NULL
      OR amount <= 0
  )
ORDER BY raw_id;
-- O005 (NULL), O010 (0)
```

**Why not just write `NOT (amount > 0)`?** When `amount` is `NULL`, `amount > 0` is `UNKNOWN`, and its negation remains `UNKNOWN`; `WHERE` drops the missing-amount row. Whenever `NULL` is invalid, check `IS NULL` explicitly or use null-safe logic.

### 8.2. Disallowed Status Values

```sql
SELECT raw_id, order_ref, status
FROM orders_stage
WHERE status IS NULL
   OR status NOT IN ('NEW', 'PAID', 'CANCELLED')
ORDER BY raw_id;
-- raw_id 114, O012, status = UNKNOWN
```

Because the literal `NOT IN` list contains **no `NULL`**, `status NOT IN (...)` works safely on known values, and `status IS NULL` catches missing statuses.

When allowed values live in a lookup table that might contain `NULL`, correlated `NOT EXISTS` avoids `NOT IN` `NULL` traps.

### 8.3. Dates Outside the Business Window

For **reproducible** results, use fixed cutoff `DATE '2025-03-15'` rather than the machine's current clock:

```sql
WITH parameters AS (
    SELECT DATE '2025-03-15' AS as_of_date
)
SELECT
    o.raw_id,
    o.order_ref,
    o.ordered_on,
    p.as_of_date
FROM orders_stage AS o
CROSS JOIN parameters AS p
WHERE o.ordered_on > p.as_of_date
ORDER BY o.raw_id;
-- O011, ordered_on = 2025-04-05
```

`as_of_date` is fixed for the exercise, **not today's date**. In production, supply the report cutoff date, pipeline watermark, or batch parameter.

A future date might be a valid **pre-order**. Only flag it as an error if the data contract guarantees `ordered_on` is an executed transaction date rather than a scheduled date.

### 8.4. Cross-Column Temporal Consistency

Rule example: load time cannot precede order date unless pre-orders are permitted:

```sql
SELECT raw_id, order_ref, ordered_on, loaded_at
FROM orders_stage
WHERE ordered_on IS NOT NULL
  AND loaded_at < ordered_on::TIMESTAMP
ORDER BY raw_id;
-- O011 in the sample dataset
```

This compares `TIMESTAMP` against the start of `ordered_on`. If timestamps span time zones, convert to **one shared time zone** first. Do not confuse business date, transaction timestamp, scheduled date, and warehouse ingestion timestamp.

## 9. Pattern 7 — Detecting Outliers Using Thresholds

An unusually large value isn't automatically wrong. Before applying statistics, ask: **is there a hard business ceiling, or just a typical distribution?**

### 9.1. Fixed Business Threshold

Suppose normal UI orders never exceed 1,000 currency units and we want to review larger ones:

```sql
SELECT raw_id, order_ref, amount
FROM orders_stage
WHERE amount > 1000
ORDER BY amount DESC, raw_id;
-- O008, 5000
```

This is an **illustrative threshold alert**. If 1,000 is an approval limit, order `5,000` needs **manual review**, not automatic rejection as corrupt data.

### 9.2. Distribution-Based Checks with Interquartile Range (IQR)

Without a hard cap, **IQR** helps surface extreme candidates:

\[
\mathrm{IQR}=Q_3-Q_1
\]

A common upper outlier fence is:

\[
\text{upper fence}=Q_3+3\times\mathrm{IQR}
\]

Factor `3` conservatively flags extreme values; depending on domain tolerance, `1.5` or another multiplier may fit better. No single factor suits every dataset.

In PostgreSQL, compute quartiles with `PERCENTILE_CONT`. To avoid double-counting `O003`, deduplicate to one row per `order_ref` first and restrict the distribution to known positive amounts:

```sql
WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_ref
            ORDER BY loaded_at DESC, raw_id DESC
        ) AS rn
    FROM orders_stage AS o
    WHERE order_ref IS NOT NULL
),
canonical_orders AS (
    SELECT order_ref, amount
    FROM ranked
    WHERE rn = 1
),
known_positive AS (
    SELECT order_ref, amount
    FROM canonical_orders
    WHERE amount > 0
),
quartiles AS (
    SELECT
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount::DOUBLE PRECISION
        ) AS q3
    FROM known_positive
)
SELECT
    k.order_ref,
    k.amount,
    q.q1,
    q.q3,
    q.q3 + 3 * (q.q3 - q.q1) AS upper_fence
FROM known_positive AS k
CROSS JOIN quartiles AS q
WHERE q.q1 IS NOT NULL
  AND q.q3 IS NOT NULL
  AND k.amount > q.q3 + 3 * (q.q3 - q.q1)
ORDER BY k.amount DESC, k.order_ref;
```

After deduplicating `O003`, **`O008 = 5,000`** stands out as an outlier candidate. Again, this only **surfaces** it for review—it could still be a legitimate large order.

### 9.3. Limits of Simple Statistical Checks

- A handful of extreme values can skew quartiles, especially on tiny samples.
- Small subgroups shouldn't be judged with rigid statistical fences.
- When `IQR = 0` because most rows share one price, specialized rules prevent false positives.
- Compare orders within the same **currency, channel, segment, and transaction type**, not mixed apples-and-oranges populations.
- Seasonality, trends, and promotions shift what counts as “normal” over time.

That is why statistical checks belong as **verification warnings**, never automated edits or cancellations.

## 10. Pattern 8 — Two-Table Reconciliation for Business Anomalies

Cross-table reconciliation often catches deeper bugs than single-column checks—for example, an order marked `PAID` whose captured payments fail to cover the order total.

### 10.1. Why Align Grain Before Joining?

In staging:

- `orders_stage` has **two rows with `order_ref = 'O003'`**.
- `payments_stage` has **two rows for `O003`**, one `CAPTURED` and one `FAILED`.

Directly joining `orders_stage` to `payments_stage` and running `SUM(p.amount)` multiplies rows across duplicates—and without filtering `CAPTURED`, sums failed attempts too.

Thus reconciliation requires three steps:

1. Pick **one canonical row per `order_ref`** by explicit priority.
2. Pre-aggregate **`CAPTURED` payments** to **one row per `order_ref`**.
3. Join the two aligned-grain sets and compare against business rules.

### 10.2. Payment Reconciliation CTE

```sql
WITH ranked_orders AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_ref
            ORDER BY loaded_at DESC, raw_id DESC
        ) AS rn
    FROM orders_stage AS o
    WHERE order_ref IS NOT NULL
),
canonical_orders AS (
    SELECT order_ref, status, amount
    FROM ranked_orders
    WHERE rn = 1
),
captured_by_order AS (
    SELECT
        p.order_ref,
        SUM(p.amount) AS captured_amount
    FROM payments_stage AS p
    WHERE p.payment_status = 'CAPTURED'
    GROUP BY p.order_ref
)
SELECT
    o.order_ref,
    o.status,
    o.amount AS order_amount,
    COALESCE(p.captured_amount, 0) AS captured_amount,
    o.amount - COALESCE(p.captured_amount, 0) AS difference
FROM canonical_orders AS o
LEFT JOIN captured_by_order AS p
    ON p.order_ref = o.order_ref
WHERE o.status = 'PAID'
  AND o.amount IS NOT NULL
  AND o.amount <> COALESCE(p.captured_amount, 0)
ORDER BY o.order_ref;
```

Output on sample data:

| order_ref | status | order_amount | captured_amount | difference |
|---|---|---:|---:|---:|
| O008 | PAID | 5000.00 | 1000.00 | 4000.00 |

**`O008`** is flagged because it is `PAID` with captured total **1,000**, leaving a **4,000** shortfall against order amount **5,000**.

Other cases:

- `O001`: 120 vs. 120 — matches.
- `O003`: 200 vs. 200 — matches after deduplicating the order and summing only `CAPTURED`.
- `O004`: 150 vs. 150 — amounts match, **yet it still has nonexistent customer `C404`**.
- `O005`: `amount = NULL` — **must not** be coalesced to `0` here; intentionally excluded so the separate **missing-amount check** catches it.
- `O010`: 0 vs. 0 — reconciles arithmetically, **yet violates our `PAID > 0` rule**.

**A zero discrepancy does not mean a record passes every rule.** Interpret each check within its own scope.

### 10.3. Separating Missing Payments from Amount Mismatches

Above, `COALESCE(p.captured_amount, 0)` treats “no `CAPTURED` row” as `0` for subtraction. That is an **illustrative policy**, not always appropriate: with delayed payment ingestion, missing payment rows can mean **data hasn't arrived yet**, not zero collected.

Check missing capture records separately:

```sql
WITH canonical AS (
    SELECT *
    FROM (
        SELECT
            o.*,
            ROW_NUMBER() OVER (
                PARTITION BY order_ref
                ORDER BY loaded_at DESC, raw_id DESC
            ) AS rn
        FROM orders_stage AS o
        WHERE order_ref IS NOT NULL
    ) AS ranked
    WHERE rn = 1
)
SELECT o.order_ref
FROM canonical AS o
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM payments_stage AS p
      WHERE p.order_ref = o.order_ref
        AND p.payment_status = 'CAPTURED'
  )
ORDER BY o.order_ref;
```

Here, **no** `PAID` order completely lacks a `CAPTURED` row, yet `O008` is under-captured and `O005` lacks an order amount. Checking **record existence** and **numeric reconciliation** separately surfaces both cleanly.

### 10.4. Bidirectional Checks

Two-table reconciliation usually runs in both directions:

- **Orders with mismatched payments**: start from orders to verify collected totals.
- **Payments without orders**: start from payments with `NOT EXISTS` to catch `O999`.

Checking only one direction misses records **present only in payments** or **present only in orders**—just like set differences `A EXCEPT B` and `B EXCEPT A`.

## 11. Pattern 9 — Detecting Missing Days or Time-Series Gaps

An absent date isn't automatically missing data. To report “no data on day X,” you first need a set of **expected dates**.

### 11.1. Generating Expected Dates with generate_series

Suppose a reporting rule expects at least **one order per day from March 1 to March 15, 2025**:

```sql
WITH expected_days AS (
    SELECT d::DATE AS business_day
    FROM GENERATE_SERIES(
        DATE '2025-03-01',
        DATE '2025-03-15',
        INTERVAL '1 day'
    ) AS g(d)
),
observed_days AS (
    SELECT DISTINCT ordered_on AS business_day
    FROM orders_stage
    WHERE ordered_on IS NOT NULL
      AND ordered_on >= DATE '2025-03-01'
      AND ordered_on <= DATE '2025-03-15'
)
SELECT e.business_day
FROM expected_days AS e
LEFT JOIN observed_days AS o
    ON o.business_day = e.business_day
WHERE o.business_day IS NULL
ORDER BY e.business_day;
```

Output: **2025-03-13, 2025-03-14, 2025-03-15**, since March 1–12 each have at least one order in sample data.

This only indicates missing data **if every day is supposed to have orders**. For low-volume stores, zero-order days are normal. To audit ETL runs themselves, check an **expected batch schedule** against **completed batches** instead of inferring pipeline health from order presence.

### 11.2. Don't Confuse Missing Dates with Non-Contiguous IDs

Auto-increment keys naturally develop **gaps** from rolled-back transactions, deletes, sequence caching, or multi-node allocation. A missing `raw_id` 115 does not prove an order disappeared.

When accounting requires **gapless document numbers**, validate the explicit **business document sequence**, never internal surrogate keys.

### 11.3. LAG for Unusual Gaps Between Events

To inspect large gaps between consecutive orders of the same customer:

```sql
WITH canonical AS (
    SELECT order_ref, customer_code, ordered_on
    FROM (
        SELECT
            o.*,
            ROW_NUMBER() OVER (
                PARTITION BY order_ref
                ORDER BY loaded_at DESC, raw_id DESC
            ) AS rn
        FROM orders_stage AS o
        WHERE order_ref IS NOT NULL
          AND customer_code IS NOT NULL
          AND ordered_on IS NOT NULL
    ) AS ranked
    WHERE rn = 1
),
with_previous AS (
    SELECT
        customer_code,
        order_ref,
        ordered_on,
        LAG(ordered_on) OVER (
            PARTITION BY customer_code
            ORDER BY ordered_on, order_ref
        ) AS previous_ordered_on
    FROM canonical
)
SELECT
    customer_code,
    order_ref,
    previous_ordered_on,
    ordered_on,
    ordered_on - previous_ordered_on AS gap_days
FROM with_previous
WHERE previous_ordered_on IS NOT NULL
ORDER BY customer_code, ordered_on, order_ref;
```

In PostgreSQL, subtracting two `DATE` values returns integer days. Add `AND ordered_on - previous_ordered_on > 30` to flag gaps exceeding 30 days.

Here, **`LAG`** measures intervals between **existing events**; it does not synthesize rows for missing dates. Single-order customers have no prior row, and non-buyers don't appear. Checking calendar completeness requires an **expected date spine** as in Section 11.1.

## 12. Pattern 10 — Unified Alert Feed with Rule Codes and Record Provenance

As rule count grows, managing dozens of queries with incompatible output schemas gets messy. Normalize results into a consistent alert shape:

| Column | Meaning |
|---|---|
| `rule_code` | Stable check code, e.g., `ORD_REF_REQUIRED` |
| `record_type` | Record category: `CUSTOMER`, `ORDER`, `PAYMENT` |
| `record_id` | Technical key of the staging row |
| `detail` | Brief explanation or offending value |

Combining three checks via `UNION ALL`:

```sql
WITH issues AS (
    SELECT
        'CUS_EMAIL_REQUIRED'::TEXT AS rule_code,
        'CUSTOMER'::TEXT AS record_type,
        c.customer_row_id::TEXT AS record_id,
        'Email missing or blank'::TEXT AS detail
    FROM customers_stage AS c
    WHERE NULLIF(BTRIM(c.email), '') IS NULL

    UNION ALL

    SELECT
        'ORD_REF_REQUIRED'::TEXT AS rule_code,
        'ORDER'::TEXT AS record_type,
        o.raw_id::TEXT AS record_id,
        'Order reference missing or blank'::TEXT AS detail
    FROM orders_stage AS o
    WHERE NULLIF(BTRIM(o.order_ref), '') IS NULL

    UNION ALL

    SELECT
        'ORD_AMOUNT_NONNEGATIVE'::TEXT AS rule_code,
        'ORDER'::TEXT AS record_type,
        o.raw_id::TEXT AS record_id,
        'Negative amount: ' || o.amount::TEXT AS detail
    FROM orders_stage AS o
    WHERE o.amount < 0
)
SELECT rule_code, record_type, record_id, detail
FROM issues
ORDER BY rule_code, record_type, record_id;
```

Output produces **4 alerts**:

| rule_code | record_type | record_id | detail |
|---|---|---|---|
| CUS_EMAIL_REQUIRED | CUSTOMER | 4 | Email missing or blank |
| CUS_EMAIL_REQUIRED | CUSTOMER | 7 | Email missing or blank |
| ORD_AMOUNT_NONNEGATIVE | ORDER | 107 | Negative amount: -20.00 |
| ORD_REF_REQUIRED | ORDER | 112 | Order reference missing or blank |

One record can fail **multiple rules**, so use `UNION ALL` to **keep every alert**, rather than `UNION` which could unexpectedly collapse alerts matching across projected columns.

### 12.1. Counting Violations per Rule

On the same `issues` CTE:

```sql
SELECT
    rule_code,
    COUNT(*) AS issue_count,
    COUNT(DISTINCT record_type || ':' || record_id) AS affected_rows
FROM issues
GROUP BY rule_code
ORDER BY rule_code;
```

`issue_count` counts alert rows; `affected_rows` counts **distinct source record keys** per rule. Since each row triggers a given rule at most once here, both counts match per rule.

To count **unique records failing at least one rule overall**, evaluate `COUNT(DISTINCT record_type || ':' || record_id)` across all of `issues`, rather than summing per-rule counts (since one row can fail multiple rules).

### 12.2. Caution When Concatenating Composite Alert Keys

`record_type || ':' || record_id` is safe only when inputs are non-`NULL` and separator characters cannot collide. Here `record_id` comes from a non-`NULL` integer key. For composite string keys that might contain delimiters, use structured columns, separate key fields, or unambiguous encoding.

In production, also capture `batch_id`, `source_system`, `observed_at`, severity, and resolution status to track trends and triage fixes. Those belong to **quality-table schema design**, not `UNION ALL` itself.

## 13. Pattern 11 — Monitoring Rates and Sudden Period Swings

Sometimes quality regressions show up in **aggregate trends** rather than individual rows—for example, missing emails jumping from 1% to 25% after an ingestion change.

### 13.1. Missingness Rate by Ingestion Date

On customers with `created_on`:

```sql
SELECT
    created_on,
    COUNT(*) AS total_rows,
    SUM(
        CASE WHEN NULLIF(BTRIM(email), '') IS NULL
             THEN 1 ELSE 0 END
    ) AS missing_email_rows,
    ROUND(
        100.0 * SUM(
            CASE WHEN NULLIF(BTRIM(email), '') IS NULL
                 THEN 1 ELSE 0 END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS missing_pct
FROM customers_stage
GROUP BY created_on
ORDER BY created_on;
```

With tiny sample sizes, daily percentages swing wildly from a single record. In production, enforce a **minimum sample threshold**, segment by **source type**, and match cadence (daily/weekly/monthly) to volume.

### 13.2. Flagging Periods Above a Threshold

Suppose policy caps missing emails at 10% per batch:

```sql
WITH by_day AS (
    SELECT
        created_on,
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NULL
        ) AS missing_rows
    FROM customers_stage
    GROUP BY created_on
)
SELECT
    created_on,
    total_rows,
    missing_rows,
    ROUND(100.0 * missing_rows / NULLIF(total_rows, 0), 2)
        AS missing_pct
FROM by_day
WHERE total_rows >= 1
  AND 1.0 * missing_rows / NULLIF(total_rows, 0) > 0.10
ORDER BY created_on;
```

`WHERE total_rows >= 1` is purely illustrative; a day with 1 customer and 1 missing email gives 100%, yet too small a sample to indicate systemic failure. Real alerting uses meaningful minimum denominators, historical baselines, and root-cause tags.

### 13.3. LAG to Compare Rates Across Consecutive Runs

On daily or per-batch quality aggregates, use `LAG`:

```sql
WITH daily AS (
    SELECT
        created_on,
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NULL
        ) AS missing_rows
    FROM customers_stage
    GROUP BY created_on
),
rates AS (
    SELECT
        created_on,
        1.0 * missing_rows / NULLIF(total_rows, 0) AS missing_rate
    FROM daily
)
SELECT
    created_on,
    missing_rate,
    LAG(missing_rate) OVER (
        ORDER BY created_on
    ) AS previous_rate
FROM rates
ORDER BY created_on;
```

`LAG` compares against the **previous existing row** in output. If March 4 had zero records in the summary, March 5 compares against March 3, not strictly **yesterday**. For contiguous daily tracking, join against a **calendar table** and define how empty days behave.

## 14. Technical Nuances That Easily Skew Quality Checks

### 14.1. NULL Differs from 0 and Literal 'NULL'

| Value | Technical Meaning |
|---|---|
| SQL `NULL` | No defined value |
| Number `0` | An actual numeric zero |
| String `''` | Empty string (in PostgreSQL) |
| String `'NULL'` | Four literal text characters N-U-L-L |
| String `'   '` | String containing whitespace |

Never blindly coalesce `NULL` to `0` in quality checks. `O005` (unknown `amount`) and `O010` (`amount = 0`) are distinct defects.

### 14.2. COUNT(*) vs. COUNT(column)

`COUNT(*)` counts **every row**, including `NULL`s in target columns. `COUNT(email)` counts rows where `email` is **non-`NULL`**, yet still counts empty strings and whitespace.

```sql
SELECT
    COUNT(*) AS rows_total,
    COUNT(email) AS non_null_emails,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(email), '') IS NOT NULL
    ) AS usable_emails
FROM customers_stage;
```

Sample output: **10** total rows, **9** non-`NULL` emails, yet only **8** non-blank emails after `BTRIM`. Being non-blank still doesn't prove valid email syntax—format validation needs additional rules.

### 14.3. JOINs Multiply Rows When Keys Duplicate

Because `orders_stage` has an order for `C002` while `customers_stage` has **two** `C002` rows:

```sql
SELECT o.raw_id, o.order_ref, c.customer_row_id
FROM orders_stage AS o
JOIN customers_stage AS c
    ON c.customer_code = o.customer_code
WHERE o.order_ref = 'O002'
ORDER BY c.customer_row_id;
```

returns **two rows** for the single order `O002`. Running `COUNT(*)` or `SUM(o.amount)` on that joined output **double-counts**.

When checking existence only, `EXISTS`/`NOT EXISTS` avoids row multiplication. When pulling attributes from a parent table, deduplicate to a **canonical parent row** or clean duplicates first before joining.

### 14.4. COUNT(DISTINCT ...) Doesn't Fix Bad JOINs

`COUNT(DISTINCT order_ref)` recovers distinct order counts, yet:

- It hides **which rows** multiplied and why.
- It skips `NULL` keys.
- It does not fix inflated `SUM(amount)`.
- It can collapse distinct records if the wrong business key is chosen.

For financial reconciliation, always **normalize each branch to clean grain** prior to joining, as in Section 10.

### 14.5. Avoid Casual NOT IN When Subqueries May Return NULL

Consider:

```sql
WHERE o.customer_code NOT IN (
    SELECT c.customer_code
    FROM customers_stage AS c
)
```

The subquery includes customer row 9 (`customer_code = NULL`). When a `NOT IN` set contains `NULL`, non-matching values evaluate to `UNKNOWN`, silently hiding genuinely orphaned orders like `C404`.

For **missing-relationship checks**, prefer:

```sql
WHERE o.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers_stage AS c
      WHERE c.customer_code = o.customer_code
  )
```

This also keeps **missing foreign keys** cleanly separated into their own check.

### 14.6. Pre-Cleaning Before Auditing Hides Original Bugs

If ingestion blindly rewrites data upfront:

- Replacing missing emails with `'unknown@example.com'`.
- Converting negative amounts to absolute values.
- Deduplicating with `DISTINCT`.
- Coercing unrecognized statuses to `'NEW'`.

then quality audits become **blind to upstream bugs**. Strong pipelines preserve raw staging or transformation logs showing **which rule altered what**. Normalization for matching should be auditable, never destructive.

## 15. Operationalizing Data Quality Checks in Production

Writing good SQL checks is step one. Running them reliably requires defining **scope, severity thresholds, scheduling, and remediation workflows**.

### 15.1. Scoping the Target Dataset

Our `SELECT` examples scan **entire staging tables**. Production pipelines often load incrementally in batches. Clarify:

- Are we validating the **latest batch** or full history?
- What arrival latency is normal?
- Has the upstream source finished loading?
- Do multiple versions of the same business key coexist?
- Were reconciled tables snapshotted as of **the same point in time**?

If payments arrive an hour after orders, immediate cross-table reconciliation emits false “missing payment” alerts. Use a **watermark** or delay buffer aligned with sync SLAs.

### 15.2. Classifying Severity Levels

Suggested tiers:

| Severity | Example | Typical Action |
|---|---|---|
| **Error** | Required order ref missing; unique key duplicated | Quarantine or block records from core load |
| **Warning** | Extreme outlier amount; potential shared normalized email | Route to review queue |
| **Info** | Day with zero orders when no daily minimum applies | Log or display on monitoring dashboard |

**Data owners and business requirements** set severity policies. Only block pipelines when downstream damage from bad data outweighs delaying delivery.

### 15.3. Metrics Worth Tracking Over Time

Common quality dimensions:

- **Completeness**: share of required fields populated with usable values.
- **Uniqueness**: duplicate key count and rows affected.
- **Validity**: share of values within allowed domains/formats.
- **Referential integrity**: orphaned foreign references.
- **Consistency**: cross-source discrepancies (order vs. payment totals).
- **Timeliness**: arrival delay relative to SLA.

Track both **error counts** and **total denominators**. Ten errors out of 100 rows vs. ten errors out of 1 million rows tell completely different stories.

### 15.4. Separating Detection, Verification, and Remediation

Recommended workflow:

```text
Raw data source
      |
      v
Quality check queries (SELECT)
      |
      v
Alert list + counts + batch/source metadata
      |
      v
Triage: definite bug / suspect / valid exception
      |
      v
Verify against business rules and source system
      |
      v
Remediate via controlled process, or document exception
      |
      v
Re-run checks + persist audit log
```

Never tack `DELETE` or `UPDATE` directly onto audit queries simply because they spotted defects. Remediation requires transactions, keys, downstream impact checks, permissions, and audit trails.

### 15.5. Database Constraints Remain Essential

Audit queries detect bad loads and legacy defects, while clean core tables should reject obvious errors upfront:

```sql
-- Illustrative core table design; do not apply to lesson staging tables.
CREATE TABLE clean_orders_example (
    order_id BIGINT PRIMARY KEY,
    order_ref TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

With a canonical customers table, add `FOREIGN KEY (customer_id) REFERENCES customers(id)`. `UNIQUE`, `NOT NULL`, `CHECK`, and `FOREIGN KEY` constraints prevent corrupt writes far more reliably than post-hoc alerts. Audit queries still cover cross-table rules like **payment totals**, **multi-table invariants**, and **statistical outliers**.

## 16. Performance and Scaling Quality Queries on Large Tables

On a few dozen sample rows, any query finishes instantly. Over millions of rows, cost matters.

### 16.1. Indexes for Deduplication and Orphan Checks

Duplicate and referential checks frequently probe `order_ref` or `customer_code`:

```sql
CREATE INDEX idx_orders_stage_order_ref
ON orders_stage (order_ref);

CREATE INDEX idx_orders_stage_customer_code
ON orders_stage (customer_code);

CREATE INDEX idx_customers_stage_customer_code
ON customers_stage (customer_code);

CREATE INDEX idx_payments_stage_order_ref
ON payments_stage (order_ref);
```

These can speed up `GROUP BY`, `JOIN`, or `NOT EXISTS` depending on plans, at the cost of extra write/storage overhead. In bulk-loaded, full-scan staging tables, indexing every column isn't always net-positive.

For normalized emails:

```sql
-- PostgreSQL: expression index if queried frequently.
CREATE INDEX idx_customers_stage_normalized_email
ON customers_stage ((LOWER(BTRIM(email))));
```

Create expression indexes only after locking down normalization expressions and verifying query plans actually benefit. If queries add `NULLIF(...)` or collations, ensure the expression matches what the planner needs.

### 16.2. Full Scans Are Often Unavoidable for Table-Wide Audits

Finding **every negative value or duplicate key** across an entire table often scans most rows. Indexes do not magically turn whole-table audits into constant-time lookups.

In batch-loaded staging, you can run intra-batch checks on the **current batch**, while still catching **cross-batch duplicates** (for example, an `order_ref` loaded yesterday and re-sent today wouldn't appear in a batch-only `GROUP BY`). Cross-batch uniqueness usually needs a canonical key registry or table-wide unique check.

### 16.3. Using EXPLAIN Intentionally

PostgreSQL example:

```sql
EXPLAIN
SELECT order_ref, COUNT(*)
FROM orders_stage
WHERE order_ref IS NOT NULL
GROUP BY order_ref
HAVING COUNT(*) > 1;
```

Inspect `EXPLAIN` for estimated hash/sort aggregates and scans; use `EXPLAIN ANALYZE` cautiously (especially never carelessly on mutating statements). Watch aggregation memory, sort spills, existence joins, and input row counts.

## 17. Dialect Differences: PostgreSQL, MySQL, SQL Server, SQLite, Oracle

Core audit patterns rely on standard SQL, with engine-specific variations:

| Need | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
|---|---|---|---|---|---|
| Check `NULL` | `IS NULL` | `IS NULL` | `IS NULL` | `IS NULL` | `IS NULL` |
| Trim whitespace | `BTRIM` or `TRIM` | `TRIM` | `TRIM` (supported versions) | `TRIM` | `TRIM` |
| Conditional count | `COUNT(*) FILTER (WHERE ...)` or `SUM(CASE ...)` | `SUM(CASE ...)` | `SUM(CASE ...)` | `FILTER` (supported versions) or `SUM(CASE ...)` | `SUM(CASE ...)` |
| Number duplicates | `ROW_NUMBER() OVER(...)` | MySQL 8.0+ | Supported | SQLite 3.25.0+ | Analytic functions |
| Expected dates | `generate_series` | Recursive CTE or calendar table | Recursive CTE / tally / calendar table | Recursive CTE or calendar table | Calendar table or row generator |
| Quartiles | `PERCENTILE_CONT` | Version/feature-dependent; or rank math | Windowed `PERCENTILE_CONT` | No built-in function in standard builds | Oracle `PERCENTILE_CONT` syntax |
| NULL-safe equals | `IS NOT DISTINCT FROM` | `<=>` | Version-dependent (`IS NOT DISTINCT FROM` in 2022+) or explicit `OR` | `IS` / `IS NOT DISTINCT FROM` by version | Version-dependent equivalent expression |

### 17.1. Key Portability Gotchas

- **Empty strings**: PostgreSQL distinguishes `''` from `NULL`. Oracle treats `''` as `NULL` in most character contexts, altering “blank after trim” behavior even when intent matches.
- **Case sensitivity**: collations may treat `'An'` and `'AN'` as equal in one DBMS/column and distinct in another. Make normalization and collations explicit during duplicate checks.
- **Dates & timestamps**: `DATE`, `DATETIME`, `TIMESTAMP`, and time-zone handling vary; never rely on unnormalized string comparisons for temporal bounds.
- **Percentages**: integer division truncates decimals in several engines; multiply by `100.0` or `CAST`, and guard denominators with `NULLIF(denominator, 0)`.
- **Aggregating ID lists**: PostgreSQL uses `ARRAY_AGG`; others use `STRING_AGG`, `GROUP_CONCAT`, `LISTAGG`, or fetch raw rows and group in application code.
- **CTEs & window functions**: very old builds lacking them need derived tables or staging steps, with different performance profiles.

Always consult **official documentation for your exact DBMS and version** rather than copying PostgreSQL `FILTER`, `ARRAY_AGG`, `BTRIM`, or `generate_series` verbatim into another engine.

## 18. Common Pitfalls

### Pitfall 1 — Using = NULL to Find Missing Values

`email = NULL` never evaluates to `TRUE`. Use `email IS NULL`, plus `TRIM`/`BTRIM` and `NULLIF` when whitespace-only values count as missing.

### Pitfall 2 — Checking IS NULL While Ignoring Blank Strings

`'   '` is still a string in PostgreSQL. Spaces-only emails pass `IS NULL`; normalize before checking.

### Pitfall 3 — Grouping All NULL Keys into One “Duplicate”

`GROUP BY order_ref` puts all `order_ref = NULL` rows in one bucket. Multiple orders missing references don't prove **one order was duplicated**. Separate **missing keys** from **duplicate populated keys**.

### Pitfall 4 — Using SELECT DISTINCT to “Deduplicate” Without Checking Keys

`DISTINCT` deduplicates across projected columns only. It cannot pick a canonical version when duplicate keys differ in status or amount, and hides staging ingestion issues.

### Pitfall 5 — Picking an Arbitrary Row from Duplicates

`ROW_NUMBER` picks deterministically only when `ORDER BY` breaks all ties. Even then, verify whether “latest loaded” actually aligns with business truth.

### Pitfall 6 — Using NOT IN on Nullable Subqueries for Orphan Checks

One `NULL` in a subquery makes `NOT IN` yield `UNKNOWN`. Prefer correlated `NOT EXISTS` for referential checks.

### Pitfall 7 — Testing Nullable Columns to Detect Failed LEFT JOINs

`LEFT JOIN ... WHERE c.email IS NULL` wrongly flags real customers who lack emails. Test a non-`NULL` join key like `c.customer_row_id IS NULL`.

### Pitfall 8 — Summing Amounts After Joining Unclean Keys

`customers_stage` duplicates `C002` and `orders_stage` duplicates `O003`. Unconstrained joins multiply rows and money. Align each side to **known clean grain** before reconciling.

### Pitfall 9 — Treating Every Statistical Outlier as Corrupt

`amount = 5000` towers over typical orders yet may be valid. Flag outliers for verification instead of editing them automatically.

### Pitfall 10 — Using COALESCE to Turn Every Missing Value into 0

`COALESCE(amount, 0)` turns “unknown amount” into “zero amount,” masking `O005`'s missing amount. Only coalesce when **0 is an agreed business policy** (e.g., treating absent `CAPTURED` payments as `0` in a specific discrepancy calculation).

### Pitfall 11 — Assuming Every Gap Day Means Pipeline Failure

Audit missing dates only against an **explicit expected schedule** after data cutoffs settle. Low-volume days legitimately have zero orders.

### Pitfall 12 — Assuming Stale Check Results Remain Valid at Fix Time

Data changes between detection and remediation. Wrap real updates in transactions, locking, or conditional checks.

### Pitfall 13 — Checking Relationships in Only One Direction

Checking “orders missing payments” misses orphaned payment `O999`. Run bidirectional checks whenever both sides should match.

### Pitfall 14 — Dropping Row Identity in Alert Outputs

Reporting only `COUNT(*) = 5` tells you errors exist without letting anyone fix them. Include technical keys, business keys, rule codes, and batch/source context.

## 19. Practice Exercises with Answers

Use the exact tables from Section 2. Predict outputs before running each query. Answers assume the **initial table state** prior to any edits.

### Exercise 1 — Missing Emails

Write a query finding customers whose `email` is `NULL` or whitespace-only.

```sql
SELECT customer_row_id, email
FROM customers_stage
WHERE NULLIF(BTRIM(email), '') IS NULL
ORDER BY customer_row_id;
```

**Answer:** **rows 4 and 7**. Plain `email IS NULL` misses row 7.

### Exercise 2 — Missing Customer Codes and Names

Write separate checks for `customer_code` and `full_name`.

**Answer:** missing `customer_code` at **customer_row_id 9**; missing `full_name` after `BTRIM` at **customer_row_id 10**.

### Exercise 3 — Duplicate Customer Codes

```sql
SELECT customer_code, COUNT(*) AS copies
FROM customers_stage
WHERE customer_code IS NOT NULL
GROUP BY customer_code
HAVING COUNT(*) > 1;
```

**Answer:** `C002` has **2 rows**: `customer_row_id` **2 and 8**.

### Exercise 4 — Duplicate Emails After Normalization

Compute `NULLIF(LOWER(BTRIM(email)), '')`, drop `NULL`s, and `GROUP BY`.

**Answer:** normalized email `an@example.com` duplicates across rows **1 and 6**. Why shouldn't you immediately delete one customer from this result alone?

### Exercise 5 — Duplicate Imported Order References

```sql
SELECT order_ref, COUNT(*) AS copies
FROM orders_stage
WHERE order_ref IS NOT NULL
GROUP BY order_ref
HAVING COUNT(*) > 1;
```

**Answer:** `O003` has **2 staging rows**, `raw_id` **103 and 104**.

### Exercise 6 — Picking the Latest Version of Duplicate Orders

Use `ROW_NUMBER() OVER (PARTITION BY order_ref ORDER BY loaded_at DESC, raw_id DESC)` to select one canonical row per non-`NULL` `order_ref`.

**Answer:** selects **raw_id 104** for `O003`; canonical set has **12 rows** (`O001–O012`). Row 112 (missing `order_ref`) must be handled separately.

### Exercise 7 — Orders with Nonexistent Customer Codes

Write `NOT EXISTS` from `orders_stage` to `customers_stage` considering only non-`NULL` `customer_code`s.

**Answer:** **`O004`**, `raw_id` **105**, customer code **`C404`**. Code `C002` has duplicate customer rows yet does exist.

### Exercise 8 — Orphaned Payments Without Orders

Write `NOT EXISTS` from `payments_stage` to `orders_stage`.

**Answer:** **`payment_id` 209**, order reference **`O999`**.

### Exercise 9 — Negative and Missing Amounts

Write one query for `amount < 0` and one for `amount IS NULL`.

**Answer:** negative amount on **`O006`** (`raw_id` 107, -20); missing amount on **`O005`** (`raw_id` 106).

### Exercise 10 — PAID Orders Without Positive Amounts

```sql
SELECT raw_id, order_ref, amount
FROM orders_stage
WHERE status = 'PAID'
  AND (amount IS NULL OR amount <= 0)
ORDER BY raw_id;
```

**Answer:** **`O005`** (`NULL`) and **`O010`** (`0`). Explain why `NOT (amount > 0)` fails to catch both.

### Exercise 11 — Invalid Statuses

```sql
SELECT raw_id, order_ref, status
FROM orders_stage
WHERE status IS NULL
   OR status NOT IN ('NEW', 'PAID', 'CANCELLED');
```

**Answer:** **`O012`**, status `UNKNOWN`.

### Exercise 12 — Future Order Dates Relative to Cutoff

Given `as_of_date = DATE '2025-03-15'`, find orders with `ordered_on > as_of_date`.

**Answer:** **`O011`** (`2025-04-05`). This is only an error if `ordered_on` strictly represents completed order dates; if pre-orders are allowed, apply a different rule.

### Exercise 13 — Reconciling PAID Orders Against CAPTURED Payments

Pick one canonical order row per `order_ref`, aggregate `payments_stage` for `payment_status = 'CAPTURED'` only, and find `PAID` orders with known amounts that fail to match.

**Answer:** **`O008`** has order amount 5,000 vs. captured 1,000, discrepancy **4,000**. Why do `O005` and `O010` need separate business checks beyond numeric reconciliation?

### Exercise 14 — Days Missing Order Records

Assume each day from **2025-03-01 to 2025-03-15** requires at least one order. Use `generate_series` and `LEFT JOIN` observed dates.

**Answer:** missing **2025-03-13, 2025-03-14, 2025-03-15** against the assumed schedule. Without a daily-order rule, those empty days do not prove errors.

### Exercise 15 — Why Does JOIN Multiply Orders?

Run:

```sql
SELECT o.order_ref, c.customer_row_id
FROM orders_stage AS o
JOIN customers_stage AS c
    ON c.customer_code = o.customer_code
WHERE o.order_ref = 'O002'
ORDER BY c.customer_row_id;
```

**Answer:** returns two rows for `O002` because `C002` matches **two staging customer rows**, 2 and 8. Use `EXISTS` when only verifying presence; if joining customer attributes, pick a canonical customer row deterministically first.

### Exercise 16 — Distinguishing Missing Keys from Broken Foreign Keys

Write two queries:

1. Orders **lacking `customer_code`**.
2. Orders **with a `customer_code` that does not exist**.

**Answer:** group 1 has **`O007`** (`raw_id` 108); group 2 has **`O004`** (`raw_id` 105, `C404`). Keep these distinct rather than lumping both into a vague “missing customer” alert when fixes differ.

### Exercise 17 — Counting Affected Records per Rule

Build CTE `issues` via `UNION ALL` combining `CUS_EMAIL_REQUIRED`, `ORD_REF_REQUIRED`, and `ORD_AMOUNT_NONNEGATIVE` from Section 12.

**Answer:** **4 total alerts**: missing email on customers 4, 7; missing order ref on `raw_id` 112; negative amount on `raw_id` 107. Production quality logs should also record timestamps, batch IDs, and source metadata.

### Exercise 18 — Why Can NOT IN Miss C404?

The customers table has a row with `customer_code = NULL`. Consider:

```sql
SELECT o.order_ref
FROM orders_stage AS o
WHERE o.customer_code NOT IN (
    SELECT c.customer_code
    FROM customers_stage AS c
);
```

**Answer:** because the subquery contains `NULL`, `NOT IN` evaluates to `UNKNOWN` for unmatched code `C404`, and `WHERE` drops it. Use correlated `NOT EXISTS` paired with `o.customer_code IS NOT NULL` to express “key is present yet absent in customers”.

## 20. Quick Reference Cheat Sheet

| Defect to Find | Common SQL Pattern | What to Avoid |
|---|---|---|
| Required column is `NULL` | `col IS NULL` | `col = NULL` |
| Empty or whitespace-only string | `NULLIF(TRIM(col), '') IS NULL` | Using `IS NULL` alone |
| Missingness rate | `COUNT(*) FILTER (...)` or `SUM(CASE...)` | Dividing by 0; unclear denominator |
| Broken foreign reference | Correlated `NOT EXISTS` | `NOT IN` with `NULL`s; confusing missing keys |
| Duplicate business key | `GROUP BY key HAVING COUNT(*) > 1` | Grouping `NULL` keys into one duplicate |
| Inline duplicate flagging | `COUNT(*) OVER (PARTITION BY key)` | Filtering window functions in same-level `WHERE` |
| Normalized duplicates | `GROUP BY LOWER(TRIM(value))` | Over-normalizing distinct keys together |
| Choosing a canonical record | `ROW_NUMBER() OVER (PARTITION BY key ORDER BY priority, unique_id)` | Arbitrary selection; immediate deletion |
| Out-of-range value | `col < min OR col > max` plus `IS NULL` when needed | Assuming `NULL` triggers inequality checks |
| Invalid enum/status | `status NOT IN (...) OR status IS NULL` | `NULL` inside `NOT IN` list |
| Statistical outliers | Business threshold, IQR/percentiles | Treating every outlier as bad data |
| Cross-source discrepancy | Align grain first, then `JOIN`/`SUM` | Joining many-to-one/many-to-many blindly |
| Missing expected dates/events | Calendar/reference spine + `LEFT JOIN`/`NOT EXISTS` | Treating every empty day as pipeline failure |
| Tracking defect trends | Period `GROUP BY` + `LAG` | Comparing non-adjacent days, tiny denominators |
| Unified audit feed | `UNION ALL` with `rule_code` and source ID | Reporting totals without traceable record keys |

## Conclusion

To **detect missing, duplicate, and anomalous data with SQL**, success comes less from memorizing syntax than from **turning quality rules into explainable predicates**:

- For **missing data**, combine `IS NULL`, `TRIM`/`BTRIM`, `NULLIF`, `NOT EXISTS`, and comparisons against expected schedules or reference tables.
- For **duplicate data**, use `GROUP BY ... HAVING COUNT(*) > 1`, `COUNT(*) OVER (...)` window counts, and carefully scoped normalization; when picking canonical rows, make `ROW_NUMBER` tie-breaking deterministic.
- For **anomalous data**, enforce domain bounds, business invariants, temporal checks, statistical thresholds, and cross-table reconciliation after aligning **data grain**.
- For **operational alerting**, surface rule codes, source row keys, severity, and impacted counts with full auditability for verification and remediation.

A single record can **pass one check while failing another**: `O004` reconciles on payment yet points to a nonexistent customer; `O010` balances at zero yet breaks the positive `PAID` rule; `O008` is both a statistical outlier and under-captured. Build SQL audits as **complementary rule suites** rather than expecting one query to label every row cleanly.

Use queries to **detect**, domain knowledge to **verify**, and transactions plus data governance to **remediate safely**. That is the foundation of trustworthy data quality in SQL systems.

# Missing Value Checks and Three-Valued Logic with NULL

A data quality pipeline reports **“no negative amounts”** after running the SQL query `WHERE NOT (amount_minor > 0)`. However, an actual order is **missing `amount_minor`**. That record does not appear in the check results. Why? In SQL, the expression `NULL > 0` is not `FALSE`—it is **`UNKNOWN`**; negating `UNKNOWN` still yields `UNKNOWN`. The `WHERE` clause only keeps rows whose condition evaluates to **`TRUE`**, so the row with a missing amount was silently skipped.

Equating `NULL` with `0`, an empty string with an absent value, or “a record that has not arrived yet” with “a missing field in an arrived record” can make a check report look green while still letting business errors slip through. Conversely, treating every `NULL` as an error will unnecessarily send fields that are **valid when left blank** into quarantine.

The lesson **“Missing Value Checks and Three-Valued Logic with NULL”** belongs to the **SQL Implementation** chapter of the **DATA_QUALITY** module. In line with the module objectives, we evaluate data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, using data profiling, rule/metric definition, anomaly detection, error record handling, pipeline monitoring, and SQL/Java—not just checking data types. This lesson uses **PostgreSQL 15+** as the concrete SQL reference, focusing on how to express **missingness and three-valued logic accurately** in both checks and pipelines.

> **Principle:** An unknown expression **is neither a PASS nor automatically a FAIL**. You must distinguish `TRUE`, `FALSE`, and `UNKNOWN`, and then map them to **defined business check outcomes**, typically `PASS`, `FAIL`, or `UNKNOWN/BLOCK`. If a required field is missing, check **`IS NULL` explicitly** instead of hoping `>`, `=`, `<>`, or `NOT` will catch the error on its own.

All events, thresholds, amounts, and results in this lesson are **hypothetical fixtures** and do not represent data from any specific organization. The SQL statements that create tables are intended only for **authorized test databases/schemas**; do not run mutating statements on production.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **SQL NULL**, empty strings, whitespace-only strings, sentinel strings, absent JSON keys, JSON `null`, optional fields, and **unarrived source records**.
2. Accurately explain three-valued logic (**TRUE, FALSE, UNKNOWN**) with `NOT`, `AND`, `OR`, and ordinary comparisons.
3. Explain why `WHERE`, `JOIN ON`, `HAVING`, `CASE WHEN`, and `CHECK` behave differently when an expression evaluates to `UNKNOWN`.
4. Use `IS NULL`, `IS NOT NULL`, `IS [NOT] DISTINCT FROM`, and `IS [NOT] TRUE/FALSE/UNKNOWN` in the right situations.
5. Avoid the pitfalls of `= NULL`, `<> NULL`, `NOT IN` containing `NULL`, a `LEFT JOIN` being turned into an inner join, and `COUNT(column)` ignoring `NULL`.
6. Design **required/optional/conditional completeness** with scope, denominators, whitespace normalization, dependent statuses, and unknown cases.
7. Compute **`COUNT(*)`, `COUNT(expr)`, `COUNT(DISTINCT expr)`, `FILTER`, `SUM`, `AVG`, and `BOOL_AND`** without letting `NULL` distort reports.
8. Build a fixture with **14 expected source events and 12 received**, of which **4 are accepted, 8 are quarantined, and there are 9 rule violations across 8 invalid events**.
9. Write PostgreSQL 15+ SQL from schemas, raw events, normalized flags, decisions, and accepted facts through to **manifest/field completeness and key/value parity**.
10. Write Java 17+ code modeling three-valued logic and evaluating required/conditional fields with reconcilable results.
11. Design monitoring, policy gates, evidence, and edge-case tests without confusing **test execution PASS** with **data ready**.

## 2. “Missing Data” Has More Than One Form

| Situation | Example | Is it SQL `NULL`? | How to handle |
|---|---|---|---|
| SQL field has no value | `customer_id IS NULL` | **Yes** | Check requiredness per contract |
| Empty string | `customer_id=''` | No | May be treated as missing after normalization |
| Whitespace-only string | `customer_id='   '` | No | `BTRIM`/normalization per policy |
| Sentinel string | `customer_id='N/A'` | No | Map per source/version; do not infer blindly |
| Zero | `amount_minor=0` | No | Valid or not depends on transaction type |
| JSON missing key | `{}` missing `customer_id` | SQL extraction may return NULL | Preserve key presence evidence |
| JSON contains literal `null` | `{"customer_id":null}` | **JSON null** is a JSON value | Distinguish before using `->>` |
| Undeclared optional field | `promo_code=NULL` | Possibly | Do not flag as error if optional |
| Status-dependent required field | Email when `FULFILLED` | May be missing | Check status first, then condition |
| Business status is also `NULL` | `status_code=NULL` | Yes | Email requiredness undecided; handle dependency |
| No source event for an expected key | 12/14 expected events | **Not a row with NULL** | Use manifest/source anti-join, not `COUNT(column)` |
| Event arrives after cutoff | Missing at as-of, eventually complete | Not necessarily | Measure on-time and eventual separately |
| Reference has no match | Merchant key has no effective row | Not necessarily | Join/anti-join and versioned reference |
| Rule has not run | No observation | Not a field NULL | `MISSING_MEASUREMENT`, not PASS |

**“Having a record with a `NULL` field”** is different from **“never having a record at all”**. An `IS NULL` check can only evaluate rows that were actually read. If the source manifest expects 14 unique events but raw only has 12, a query on raw **cannot invent the two missing rows on its own to check `customer_id IS NULL`**.

### 2.1. Semantics Determine Missingness

For example:

- `contact_email` may be **optional** for `SUBMITTED`, **required** for `FULFILLED`.
- `promo_code` may be optional in all statuses.
- `amount_minor=0` may be valid for an adjustment type, yet invalid for `SALE` under the illustrative rule.
- `order_status='CANCELLED'` may be valid in another domain; in **this fixture**, the valid status set consists only of `SUBMITTED` and `FULFILLED`.

Do not replace a **business definition** with a generic technical rule such as “all empty strings and all zeros are invalid.” The Data Owner/Steward must govern the definition; SQL only enforces the exact approved version.

## 3. Running Fixture: 14 Expected, 12 Observed

We assume:

```text
data_product         = orders_curated
source_system        = ORDER_API
tenant               = T1
source_snapshot_id   = snap-W0-v1
source_window_utc    = [2026-12-10T10:00:00Z,
                        2026-12-10T10:10:00Z)
source_cutoff_utc    = 2026-12-10T10:16:00Z
source_manifest      = CLOSED, VERIFIED
expected_unique      = 14
observed_raw_unique  = 12
expected P0/P1       = 7/7
observed P0/P1       = 6/6
event_kind           = SALE for every observed event
valid_status         = SUBMITTED, FULFILLED
required_customer    = normalized nonblank for all events
required_amount      = non-NULL and >0 for SALE
required_email       = nonblank only when FULFILLED
accepted_to_fact     = exact business key/amount/currency
```

The twelve events:

| Event | Partition | Status | Customer | Email | Amount VND minor | Notes |
|---|---|---|---|---|---:|---|
| E001 | P0 | SUBMITTED | C001 | `NULL` | 10,000 | **Valid**: email optional |
| E002 | P0 | FULFILLED | C002 | a@example.test | 20,000 | Valid |
| E003 | P0 | FULFILLED | **`NULL`** | b@example.test | 30,000 | Missing customer |
| E004 | P0 | FULFILLED | **`'   '`** | **`NULL`** | 40,000 | Missing customer **and** email |
| E005 | P0 | SUBMITTED | C005 | `NULL` | **`NULL`** | Missing amount |
| E006 | P0 | SUBMITTED | C006 | `NULL` | **0** | Invalid SALE amount |
| E007 | P1 | FULFILLED | C007 | **`'   '`** | 70,000 | Missing email per status |
| E008 | P1 | FULFILLED | C008 | c@example.test | **-500** | Invalid SALE amount |
| E009 | P1 | SUBMITTED | **`' C009 '`** | `NULL` | 90,000 | Valid after trim |
| E010 | P1 | **`NULL`** | C010 | `NULL` | 100,000 | Missing status; email requiredness unknown |
| E011 | P1 | **CANCELLED** | C011 | `NULL` | 110,000 | Status not in fixture enum |
| E012 | P1 | FULFILLED | C012 | d@example.test | 120,000 | Valid |

Here `NULL` in the table represents an **actual SQL NULL value**, not the text `'NULL'`. The `NULL` email on E001/E005/E006/E009 is **allowed** because the status is `SUBMITTED`. E004 causes **two violations on the same event**, so you must not sum rule violation counts and call that the unique invalid record count.

### 3.1. Results That Must Be Correct

| Metric | Expected |
|---|---:|
| Source unique coverage | **12/14 = 85.7143%** |
| Customer actual SQL NULL | **1** (E003) |
| Customer blank-only | **1** (E004) |
| Customer semantic missing | **2** (E003, E004) |
| Customer completeness | **10/12 = 83.3333%** |
| Amount SQL NULL | **1** (E005) |
| Amount `>0` TRUE/FALSE/UNKNOWN | **9 / 2 / 1** |
| Status NULL / invalid enum | **1 / 1** |
| Status in valid set | **10/12** |
| FULFILLED events | **6** |
| FULFILLED email missing | **2** (E004, E007) |
| Conditional email completeness | **4/6 = 66.6667%** |
| Unique accepted / quarantined | **4 / 8** |
| Rule violation occurrences | **9**, across **8 invalid events** |
| Accepted/observed | **4/12 = 33.3333%** |
| Usable/expected | **4/14 = 28.5714%** |
| Accepted-to-fact keys | **4** |
| Accepted-to-fact total VND | **240,000** |
| Accepted-to-fact key/value diff | **0** |

**Do not assign amounts, IDs, or quality values to the two expected events that have not arrived from the source.** If the manifest only provides expected counts per partition, report **missing count = 1 in P0 and 1 in P1**; do not fabricate E013/E014 as the unarrived IDs.

## 4. What Is SQL NULL Logically?

In SQL, `NULL` represents an **absent/undetermined value** in an expression; it is not an ordinary value that can be compared with `=`. The three values of a **SQL search condition** are:

- `TRUE`: the expression holds.
- `FALSE`: the expression does not hold.
- `UNKNOWN`: SQL cannot conclude true or false from operands containing `NULL`.

In PostgreSQL, the `BOOLEAN` type accepts `TRUE`, `FALSE`, and `NULL`; when evaluated in a logical context, boolean `NULL` corresponds to **`UNKNOWN`**. This is not the string value `'UNKNOWN'`.

Example:

```sql
SELECT
    5 > 0                    AS ordinary_true,
    5 < 0                    AS ordinary_false,
    NULL::INTEGER > 0        AS unknown_comparison,
    NULL::INTEGER = NULL     AS unknown_equality,
    NULL::INTEGER <> NULL    AS unknown_inequality,
    NULL::INTEGER IS NULL    AS explicit_null_test;
```

The result of the three comparisons containing `NULL` is **SQL NULL** (logically UNKNOWN); the final check `IS NULL` returns **TRUE**.

### 4.1. “NULL Equals NULL” Does Not Use the `=` Operator

Two values that are both missing do not prove they represent the same piece of information:

```sql
SELECT
  (NULL::TEXT = NULL::TEXT)
      AS equality_unknown,
  (NULL::TEXT IS NULL)
      AS explicit_missing_true,
  (NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT)
      AS null_safe_same_true,
  (NULL::TEXT IS DISTINCT FROM NULL::TEXT)
      AS null_safe_different_false;
```

`IS NOT DISTINCT FROM` is a **null-safe comparison**, useful for diffs and versioned reconciliation. It does not mean any two business `NULL` values should be treated as the same business key.

### 4.2. Do Not Infer Meaning from Screen Display

An SQL client might render `NULL` as an empty cell, the text `(null)`, or another symbol. A blank cell rendered by a client **does not prove** the column holds an empty string. Query `IS NULL` and export typed diagnostics; do not rely on screenshots.

## 5. Truth Tables for NOT, AND, and OR

### 5.1. Negation

| A | `NOT A` |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| **UNKNOWN** | **UNKNOWN** |

SQL equivalent:

```sql
SELECT
    NOT TRUE                 AS false_result,
    NOT FALSE                AS true_result,
    NOT NULL::BOOLEAN        AS unknown_result;
```

### 5.2. AND Operation

| A | B=TRUE | B=FALSE | B=UNKNOWN |
|---|---|---|---|
| **TRUE** | TRUE | FALSE | UNKNOWN |
| **FALSE** | FALSE | FALSE | FALSE |
| **UNKNOWN** | UNKNOWN | FALSE | UNKNOWN |

**FALSE AND UNKNOWN = FALSE** because having just one FALSE operand makes the conjunction definitely false.

### 5.3. OR Operation

| A | B=TRUE | B=FALSE | B=UNKNOWN |
|---|---|---|---|
| **TRUE** | TRUE | TRUE | TRUE |
| **FALSE** | TRUE | FALSE | UNKNOWN |
| **UNKNOWN** | TRUE | UNKNOWN | UNKNOWN |

**TRUE OR UNKNOWN = TRUE** because having just one TRUE operand makes the disjunction definitely true.

### 5.4. Run the Truth Tables Directly in PostgreSQL

```sql
WITH v(label,flag) AS (
  VALUES
    ('T',TRUE),
    ('F',FALSE),
    ('U',NULL::BOOLEAN)
)
SELECT
    a.label AS a,
    b.label AS b,
    a.flag AND b.flag AS and_result,
    a.flag OR  b.flag AS or_result,
    NOT a.flag AS not_a
FROM v a CROSS JOIN v b
ORDER BY a.label,b.label;
```

There are nine A×B pairs. If a tool displays blank cells for UNKNOWN, also use:

```sql
WITH v(label,flag) AS (
  VALUES ('T',TRUE),
         ('F',FALSE),
         ('U',NULL::BOOLEAN)
)
SELECT
    label,
    CASE
      WHEN flag IS TRUE THEN 'TRUE'
      WHEN flag IS FALSE THEN 'FALSE'
      ELSE 'UNKNOWN'
    END AS explicit_truth
FROM v;
```

**Key takeaway:** Using `CASE WHEN expr THEN ... ELSE ...` directly can lump **FALSE and UNKNOWN** together into the `ELSE` branch. When reporting data quality rules, **separate all three** if UNKNOWN needs distinct handling.

## 6. WHERE Only Keeps TRUE Conditions

Practical definition:

```text
WHERE expression = TRUE      → keep row
WHERE expression = FALSE     → drop row
WHERE expression = UNKNOWN   → also drop row
```

For example, on the fixture, if we want to detect non-positive amounts:

```sql
SELECT event_id,amount_minor
FROM dqnull_raw_event
WHERE amount_minor<=0
ORDER BY event_id;
```

The result is only **E006 (0)** and **E008 (-500)**. **E005 (NULL) does not appear**, because `NULL<=0` is UNKNOWN.

The right check when `amount_minor` is **required for SALE**:

```sql
SELECT event_id,amount_minor,
       CASE
         WHEN amount_minor IS NULL
           THEN 'MISSING_AMOUNT'
         WHEN amount_minor<=0
           THEN 'INVALID_SALE_AMOUNT'
         ELSE 'PASS'
       END AS amount_rule
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND event_kind='SALE'
  AND (
      amount_minor IS NULL
      OR amount_minor<=0
  )
ORDER BY event_id;
```

Result: **E005=MISSING_AMOUNT**, **E006/E008=INVALID_SALE_AMOUNT**. This SQL **does not rely on `UNKNOWN`** to represent a missing-value error.

### 6.1. `NOT (x>0)` Does Not Mean “x Is Invalid”

```sql
SELECT event_id,amount_minor
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND NOT (amount_minor>0)
ORDER BY event_id;
```

This only returns E006/E008; E005 is still excluded because `NOT UNKNOWN = UNKNOWN`. To check “amount is required and positive”:

```sql
WHERE amount_minor IS NULL
   OR amount_minor<=0
```

However, this predicate only fits **event_kind SALE** under the fixture's contract. Refunds/credits may have different domain rules; check for a valid `event_kind` first.

## 7. IS NULL and IS NOT NULL: Exact Presence Checks

Instead of:

```sql
-- SEMANTICALLY WRONG: does not detect SQL NULL.
WHERE customer_id = NULL

-- ALSO WRONG: does not detect SQL NULL.
WHERE customer_id <> NULL
```

Use:

```sql
SELECT event_id
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NULL;
```

Expected: only **E003**. To check non-null:

```sql
SELECT COUNT(*) AS non_null_customer_rows
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NOT NULL;
```

Result: **11**—but **E004 is still a whitespace-only string**, so it does not yet meet semantic completeness.

### 7.1. IS TRUE, IS FALSE, IS UNKNOWN

PostgreSQL supports evaluating truth categories directly:

```sql
SELECT
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS TRUE
  ) AS positive_true,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS FALSE
  ) AS positive_false,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS UNKNOWN
  ) AS positive_unknown
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected: **9 TRUE, 2 FALSE, 1 UNKNOWN**. Total **9+2+1=12**, because the entire population is partitioned. If you only count TRUE/FALSE, an unclassified row disappears from the denominator.

### 7.2. Checking a Boolean Expression Is Not Checking a Business Value

`(amount_minor>0) IS UNKNOWN` only states that the comparison result is undetermined; in this simple predicate the cause is `amount_minor IS NULL`. However, with a complex expression containing multiple nullable operands, you must identify **which operand is missing** and assign an appropriate reason code. Do not emit a generic `UNKNOWN` label and lose the ability to fix the source.

## 8. Using IS DISTINCT FROM for Null-Safe Comparisons

The operators `IS DISTINCT FROM` and `IS NOT DISTINCT FROM` **always return TRUE or FALSE**, never UNKNOWN due to `NULL`.

| A | B | `A = B` | `A IS DISTINCT FROM B` | `A IS NOT DISTINCT FROM B` |
|---|---|---|---|---|
| 5 | 5 | TRUE | FALSE | TRUE |
| 5 | 7 | FALSE | TRUE | FALSE |
| 5 | NULL | UNKNOWN | TRUE | FALSE |
| NULL | 5 | UNKNOWN | TRUE | FALSE |
| NULL | NULL | UNKNOWN | FALSE | TRUE |

SQL:

```sql
WITH pairs(a,b) AS (
  VALUES
    (5::INTEGER,5::INTEGER),
    (5,7),
    (5,NULL::INTEGER),
    (NULL::INTEGER,5),
    (NULL::INTEGER,NULL::INTEGER)
)
SELECT
    a,b,
    a=b AS ordinary_equal,
    a IS DISTINCT FROM b AS changed,
    a IS NOT DISTINCT FROM b AS same_value
FROM pairs;
```

### 8.1. Use in Source→Fact Reconciliation

When comparing a value before and after transformation:

```sql
WHERE source_amount IS DISTINCT FROM fact_amount
   OR source_currency IS DISTINCT FROM fact_currency
```

If one side is NULL and the other has a value, the check returns **TRUE** and does not miss the mismatch. However, if **both amounts are NULL**, `IS DISTINCT FROM` returns FALSE. That **does not prove validity** if amount is a required field: you must check `source_amount IS NULL` as a **separate requiredness gate**.

### 8.2. Do Not Use Null-Safe Equality to “Match All NULL Keys”

`a.event_id IS NOT DISTINCT FROM b.event_id` can match two rows that both have a `NULL event_id`. If there are multiple NULL rows on both sides, the join can turn into a **many-to-many fan-out**. Business identity must be verified as **non-null and unique before joining**, rather than turning missing keys into valid join keys.

## 9. NOT IN Containing NULL: A Classic Pitfall

Consider the expression:

```sql
SELECT
    x,
    x IN (10,NULL) AS in_result,
    x NOT IN (10,NULL) AS not_in_result
FROM (
  VALUES
    (10::INTEGER),
    (20::INTEGER),
    (NULL::INTEGER)
) AS t(x);
```

This produces:

| x | `x IN (10,NULL)` | `x NOT IN (10,NULL)` |
|---|---|---|
| 10 | TRUE | FALSE |
| 20 | UNKNOWN | **UNKNOWN** |
| NULL | UNKNOWN | UNKNOWN |

For x=20, SQL cannot conclude `20 <> NULL`; the `NOT IN` expression evaluates to UNKNOWN. Therefore:

```sql
SELECT x
FROM (VALUES (10),(20)) AS t(x)
WHERE x NOT IN (10,NULL);
```

**Returns no rows**, even though 20 is not equal to 10.

### 9.1. NOT IN with a Subquery Is Even More Dangerous

Suppose the list of processed IDs accidentally contains a `NULL`:

```sql
SELECT r.event_id
FROM dqnull_raw_event r
WHERE r.event_id NOT IN (
  SELECT processed_id
  FROM some_result_table
);
```

If `some_result_table.processed_id` contains `NULL`, non-matching IDs may fail to be returned due to UNKNOWN. Do not treat an “empty anti-list” as proof that no events are missing.

**Common safe approach:**

```sql
SELECT r.event_id
FROM dqnull_raw_event r
WHERE r.source_snapshot_id='snap-W0-v1'
  AND NOT EXISTS (
    SELECT 1
    FROM dqnull_decision d
    WHERE d.source_snapshot_id=r.source_snapshot_id
      AND d.tenant_id=r.tenant_id
      AND d.source_system=r.source_system
      AND d.event_id=r.event_id
  );
```

`NOT EXISTS` asks whether **a row satisfying the condition exists**; it is immune to a stray NULL value in the projection of `NOT IN`. **Still, the join condition must use the proper business identity**, without implicitly treating NULL IDs as valid.

### 9.2. When Is NOT IN Still Appropriate?

If the value set **is proven to contain no NULLs** by schema/constraints and scope, `NOT IN` can be valid. You do not necessarily have to ban the syntax; you need to **verify the assumption**. During RCA, if an anti-join returns unexpected results, check the right-hand source for `NULL` before concluding there are no missing keys.

## 10. JOIN ON with NULL Keys and LEFT JOIN Losing Rows

### 10.1. JOIN Only Accepts Pairs Where ON Evaluates to TRUE

If:

```sql
ON a.customer_id = b.customer_id
```

and one side has `customer_id IS NULL`, the predicate is UNKNOWN and **does not match**. This is usually desirable when the key is required and NULL is an error that must be quarantined. Do not attempt `COALESCE(customer_id,'UNKNOWN')` on both sides, because hundreds of records missing a key would be falsely joined into a single fabricated entity.

### 10.2. Table Conditions Must Be Placed in the Right Clause

Illustrative example with a customer reference:

```sql
WITH customer_ref(customer_id,is_active) AS (
    VALUES
      ('C001',TRUE),
      ('C002',TRUE),
      ('C009',FALSE)
)
SELECT r.event_id,r.customer_id,
       x.is_active
FROM dqnull_raw_event r
LEFT JOIN customer_ref x
  ON x.customer_id=
     NULLIF(BTRIM(r.customer_id),'')
 AND x.is_active=TRUE
WHERE r.source_snapshot_id='snap-W0-v1'
ORDER BY r.event_id;
```

The join preserves **all raw events**, even though the reference has no match or no active row for many keys. If you move `x.is_active=TRUE` from `ON` to `WHERE`, rows lacking a reference match are filtered out: the `LEFT JOIN` effectively behaves like an **INNER JOIN** in practice.

### 10.3. Finding Unmatched References Without Conflating Them with Missing Customers

```sql
WITH customer_ref(customer_id,is_active) AS (
    VALUES ('C001',TRUE),('C002',TRUE),('C009',FALSE)
)
SELECT r.event_id,
       NULLIF(BTRIM(r.customer_id),'') AS customer_key
FROM dqnull_raw_event r
LEFT JOIN customer_ref x
  ON x.customer_id=
       NULLIF(BTRIM(r.customer_id),'')
 AND x.is_active=TRUE
WHERE r.source_snapshot_id='snap-W0-v1'
  AND NULLIF(BTRIM(r.customer_id),'') IS NOT NULL
  AND x.customer_id IS NULL
ORDER BY r.event_id;
```

Only check **nonblank customer keys** at the reference layer so you do not report E003/E004 as both `MISSING_CUSTOMER` and `REFERENCE_NOT_FOUND` as if they were two independent causes. “Not active” and “not found” results may require distinct reason codes; this query groups them into **no enabled reference match**, and a separate query is needed if policy distinguishes them.

**Note:** The reference in this example has only three rows to illustrate the join and is **not** a complete source of truth for the fixture. Do not use it to alter the 4 defined accepted events; an actual pinned reference snapshot and separate rules are needed before adding a reference gate to decisions.

## 11. CHECK Constraints and the Pitfall of Accepted UNKNOWNs

PostgreSQL `CHECK` considers a constraint satisfied when the expression evaluates to **TRUE or UNKNOWN**; only **FALSE** is rejected. This is one of the most important differences between `CHECK` and a “required + valid” validation rule.

### 11.1. Demo Using a TEMP Table in a Sandbox

```sql
CREATE TEMP TABLE dqnull_check_weak (
    amount_minor NUMERIC(20,0),
    CHECK (amount_minor>0)
);

INSERT INTO dqnull_check_weak(amount_minor)
VALUES (10000),(NULL);

SELECT * FROM dqnull_check_weak;
```

**Both 10000 and NULL are accepted.** Because `NULL>0` returns UNKNOWN, not FALSE.

A stricter way to express it:

```sql
CREATE TEMP TABLE dqnull_check_strict (
    amount_minor NUMERIC(20,0) NOT NULL,
    CHECK (amount_minor>0)
);
```

Or:

```sql
CREATE TEMP TABLE dqnull_check_strict_explicit (
    amount_minor NUMERIC(20,0),
    CHECK (
      amount_minor IS NOT NULL
      AND amount_minor>0
    )
);
```

### 11.2. Why Not Put NOT NULL on Every Raw Field?

In **curated/fact** tables for accepted events, `NOT NULL` is sensible defense in depth. However, at **raw landing**, rejecting an entire event as soon as a field parses as `NULL` can cause the pipeline to **lose source evidence and hide a source gap**. A generally safer design is:

```text
raw immutable / attempts:
  preserve NULL or malformed payload with ingest provenance
      ↓
validation:
  missing/invalid reason code
      ↓
quarantine:
  restricted evidence + responsible owner
      ↓
accepted curated:
  enforce NOT NULL, domain CHECK, uniqueness, parity
```

If `event_id` itself is NULL, it may not be possible to create a row in a keyed raw table with a PK. You need a **landing attempts/quarantine envelope** with a non-NULL `delivery_id` to preserve the payload and the reason `MISSING_EVENT_ID`, instead of dropping events that lack a business key.

### 11.3. CHECK Enum Does Not Catch NULL Without NOT NULL

```sql
CREATE TEMP TABLE dqnull_status_weak (
  status_code TEXT CHECK (
    status_code IN ('SUBMITTED','FULFILLED')
  )
);
```

`status_code=NULL` is still permitted by `CHECK`. If status is required, add `NOT NULL` or `CHECK(status_code IS NOT NULL AND ...)`. At the raw stage, preserving NULL and then evaluating/quarantining with a reason code helps RCA.

## 12. Using COALESCE, NULLIF, and BTRIM for the Right Purpose

### 12.1. NULLIF(BTRIM(x),'') Normalizes Blanks

```sql
SELECT
  event_id,
  customer_id,
  NULLIF(BTRIM(customer_id),'')
    AS normalized_customer,
  NULLIF(BTRIM(customer_id),'') IS NULL
    AS missing_customer
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

- E003: `customer_id=NULL` → normalized NULL.
- E004: `customer_id='   '` → `BTRIM` produces `''` → `NULLIF(...,'')` produces NULL.
- E009: `' C009 '` → `'C009'`, still present.

**You must keep the raw value** for auditability. Normalization creates a **derived column** and does not erase evidence containing anomalous whitespace.

### 12.2. BTRIM Does Not Normalize All Unicode Whitespace

By default, `BTRIM(text)` strips **space characters as defined by PostgreSQL** from both ends; it does not automatically guarantee handling all tabs, NBSPs, or Unicode whitespace across every locale/source. If a source contains special whitespace characters, define an explicit normalization policy and test against encoding, collation, and version. Do not assume Java's `String.strip()` and PostgreSQL's `BTRIM()` behave identically for all Unicode characters.

### 12.3. COALESCE for Presentation Differs from Coalescing for Validation

Reasonable when rendering a report:

```sql
SELECT
  event_id,
  COALESCE(
    NULLIF(BTRIM(customer_id),''),
    '[MISSING]'
  ) AS customer_display
FROM dqnull_raw_event;
```

However, if you write:

```sql
COALESCE(amount_minor,0) AS amount_minor
```

before computing completeness, E005 is turned into **0** and the true root error **MISSING_AMOUNT** is masked. When zero is valid in another domain, that distortion becomes even harder to spot.

**If imputation is strictly required**, store `raw_amount_minor`, `imputed_amount_minor`, `imputation_rule_version`, and `was_imputed` separately; consumers must approve using imputed values. Do not treat an imputed value as verified accuracy.

### 12.4. COALESCE Does Not Handle Empty Strings

`COALESCE('', 'MISSING')` returns an empty string, because `''` is not NULL in PostgreSQL. To treat blank strings as missing by definition:

```sql
COALESCE(NULLIF(BTRIM(customer_id),''),'[MISSING]')
```

**Other DBMSs may have different empty-string rules**; this lesson specifies PostgreSQL 15+ behavior.

## 13. Conditional Requiredness: When the Dependent Condition Is Also NULL

Fixture rule:

```text
IF status_code = 'FULFILLED'
  THEN contact_email must be nonblank
ELSE IF status_code = 'SUBMITTED'
  THEN email is optional
ELSE
  status is missing/invalid → do not silently infer policy
```

SQL that overlooks `NULL` handling often writes:

```sql
WHERE status_code='FULFILLED'
  AND contact_email IS NULL
```

Wrong under the business rule because:

1. **E007** has a whitespace-only email, not SQL NULL.
2. **E010** has NULL status: the condition `status='FULFILLED'` is UNKNOWN. You cannot automatically assume email is optional.
3. **E011** has status CANCELLED: not part of the valid policy; status must fail first.

### 13.1. Safe Predicate for Conditional Email

```sql
SELECT
    event_id,status_code,contact_email,
    (
      status_code IS NOT DISTINCT FROM 'FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NULL
    ) AS missing_required_email
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

Returns `TRUE` only for **E004 and E007**. For E010 with NULL status, `IS NOT DISTINCT FROM 'FULFILLED'` returns **FALSE** rather than UNKNOWN. However, **E010 must not be called PASS**: a **separate `MISSING_STATUS` rule** must block it.

### 13.2. Counting the Conditional Denominator Properly

```sql
SELECT
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS applicable_fulfilled,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NULL
  ) AS missing_email,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NOT NULL
  ) AS present_email,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
  ) AS unknown_dependency_status,
  COUNT(*) FILTER (
    WHERE status_code IS NOT NULL
      AND status_code NOT IN ('SUBMITTED','FULFILLED')
  ) AS invalid_dependency_status
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected: **6 applicable, 2 missing, 4 present, 1 unknown status, 1 invalid status**. `4/6` is **completeness over the six confirmed FULFILLED events**; do not report “all events were evaluated for required email” since two events have invalid/missing statuses.

## 14. COUNT(*), COUNT(column), and COUNT(DISTINCT)

SQL aggregates behave as follows:

- `COUNT(*)` counts **all rows**, even if columns are nullable.
- `COUNT(expression)` counts only rows where the expression is **not NULL**.
- `COUNT(DISTINCT expression)` counts **distinct non-NULL values** of an expression.
- `GROUP BY nullable_column` creates **one group** for rows that have NULL in the grouping column.
- `SUM/AVG/MIN/MAX(expression)` normally ignore NULL operands; when no qualifying values exist, many aggregates return NULL rather than 0.

### 14.1. On the Fixture's customer_id

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(customer_id) AS sql_non_null_customers,
    COUNT(NULLIF(BTRIM(customer_id),''))
      AS semantic_present_customers,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
    ) AS sql_null_customers,
    COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND BTRIM(customer_id)=''
    ) AS blank_only_customers
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected:

```text
all_rows                    = 12
sql_non_null_customers      = 11
semantic_present_customers  = 10
sql_null_customers          = 1
blank_only_customers        = 1
```

Using `COUNT(customer_id)/COUNT(*)=11/12` reports 91.67% completeness—**higher** than the semantic completeness `10/12=83.33%` because it counts blank E004 as having a customer.

### 14.2. COUNT(email) Ignores Business Conditions

```sql
SELECT
    COUNT(contact_email) AS raw_non_null_email,
    COUNT(NULLIF(BTRIM(contact_email),''))
      AS nonblank_email
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Result: **5** raw non-null and **4** nonblank. Yet **required email completeness must use `4/6`**, not `4/12` or `4/5`, because the field is only required when `FULFILLED`.

### 14.3. Count Distinct and NULL

```sql
SELECT
    COUNT(DISTINCT customer_id)
      AS distinct_raw_customer_values,
    COUNT(DISTINCT NULLIF(BTRIM(customer_id),''))
      AS distinct_normalized_nonblank
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

If the source has multiple `NULL`/blank values or varying whitespace, the two numbers can differ. **`COUNT(DISTINCT)` is not a missingness check**; you must measure missingness and uniqueness separately on the **proper business key**.

## 15. Boolean Aggregates Can Hide UNKNOWN

A seemingly convenient check:

```sql
SELECT
    BOOL_AND(amount_minor>0) AS all_amounts_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

In the fixture, E006/E008 are FALSE so the result is FALSE. Now imagine every other amount were positive and only E005 were `NULL`: PostgreSQL's `BOOL_AND` aggregate **ignores NULL operands**, so it can return **TRUE** even though one row was never checked.

### 15.1. Do Not Patch It with an Outer COALESCE

```sql
COALESCE(BOOL_AND(amount_minor>0),FALSE)
```

If the aggregate saw several TRUEs and one UNKNOWN, `BOOL_AND` already returned TRUE; an outer `COALESCE` **fails to detect the skipped NULL**.

### 15.2. Use Total Categories or COALESCE Before Aggregating

If policy defines `NULL amount = violation` and the scope is all SALE events:

```sql
SELECT
    BOOL_AND(
      COALESCE(amount_minor>0,FALSE)
    ) AS every_sale_amount_required_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Or more transparently:

```sql
SELECT
  COUNT(*) AS assessed,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS TRUE
  ) AS valid_amount,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS FALSE
  ) AS invalid_nonpositive_amount,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS UNKNOWN
  ) AS missing_or_unknown_amount
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Result: **12/9/2/1**. A **TRUE/FALSE/UNKNOWN** breakdown table is better than a single summary boolean when DQ needs reason codes and denominators.

### 15.3. An Empty Set Is Not the Same as All Rows Passing

An aggregate with zero input rows can yield:

```sql
SELECT
  COUNT(*) AS rows_count,
  SUM(amount_minor) AS amount_sum,
  BOOL_AND(amount_minor>0) AS all_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='no-such-snapshot';
```

`COUNT(*)=0`, while `SUM` and `BOOL_AND` are NULL. If the source has **expected=0/observed=0** and is verified, that may be `EMPTY_VALID` per contract; if expected>0 yet no events arrived, you must emit **BLOCK_SOURCE_MISSING**. **Do not use `COALESCE(SUM(...),0)` to equate an unreceived source feed with a total amount of 0.**

## 16. GROUP BY, ORDER BY, and UNIQUE with NULL

### 16.1. GROUP BY Collapses NULLs into One Group

```sql
SELECT
    status_code,
    COUNT(*) AS events
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY status_code
ORDER BY status_code NULLS FIRST;
```

Result:

```text
NULL         1
CANCELLED    1
FULFILLED    6
SUBMITTED    4
```

This is a **statistical grouping**; it does not mean two rows with NULL status share “the same validated business status.”

### 16.2. Default UNIQUE Can Allow Multiple NULLs

In PostgreSQL 15+, a standard unique constraint treats NULLs as distinct for uniqueness purposes:

```sql
CREATE TEMP TABLE dqnull_default_unique (
  external_id TEXT UNIQUE
);

INSERT INTO dqnull_default_unique(external_id)
VALUES (NULL),(NULL);
```

Two NULLs can be inserted. PostgreSQL 15+ provides an option:

```sql
CREATE TEMP TABLE dqnull_strict_unique (
  external_id TEXT UNIQUE NULLS NOT DISTINCT
);
```

In this table, two NULLs in the same column will trigger a uniqueness conflict. **However, if the business key is required, `NOT NULL` remains the foundational constraint**; “allowing at most one NULL” does not mean accepting an event that lacks a valid identity.

### 16.3. ORDER BY Should Specify NULL Positioning

```sql
ORDER BY amount_minor NULLS LAST
```

This only affects **display/sort order**; it does not turn NULL into an amount. When exporting top/bottom anomalies, document how missing values are handled so NULLs are not accidentally treated as maximum or minimum values.

## 17. JSONB: An Absent Key Differs from JSON null, and Both Differ from the String "null"

When the source is JSON, you must distinguish:

```json
{}
{"customer_id": null}
{"customer_id": ""}
{"customer_id": "null"}
{"customer_id": "C001"}
```

In PostgreSQL `jsonb`, the syntax `payload ? 'customer_id'` checks **key presence**; `payload->'customer_id'` returns JSON null or SQL NULL if the key is absent; `payload->>'customer_id'` returns text and usually returns SQL NULL for both JSON null and a missing key.

### 17.1. SQL Classification Without Losing Evidence

```sql
WITH p(label,payload) AS (
  VALUES
    ('absent','{}'::JSONB),
    ('json_null','{"customer_id":null}'::JSONB),
    ('empty','{"customer_id":""}'::JSONB),
    ('string_null','{"customer_id":"null"}'::JSONB),
    ('value','{"customer_id":"C001"}'::JSONB)
)
SELECT
    label,
    payload ? 'customer_id' AS has_key,
    JSONB_TYPEOF(payload->'customer_id') AS json_type,
    payload->>'customer_id' AS extracted_text,
    NULLIF(BTRIM(
      payload->>'customer_id'
    ),'') IS NULL AS semantic_missing_basic
FROM p
ORDER BY label;
```

| label | has_key | json_type | extracted_text | Basic missing |
|---|---|---|---|---|
| absent | FALSE | SQL NULL | SQL NULL | TRUE |
| json_null | TRUE | `null` | SQL NULL | TRUE |
| empty | TRUE | `string` | `''` | TRUE |
| string_null | TRUE | `string` | `'null'` | **FALSE** |
| value | TRUE | `string` | `'C001'` | FALSE |

If the source contract treats the string `'null'` as a missingness sentinel, you need a **source/versioned mapping rule**. Do not automatically treat every literal “null” in text as missing; some domains allow that literal.

### 17.2. Do Not Flatten JSON and Forget Structural Errors

If the schema requires **the key to be present**, `{}` and `{"customer_id":null}` can represent **two different violation types**: `MISSING_KEY` and `EXPLICIT_NULL`. `->>` returns NULL for both, so storing only extracted text prevents root-cause analysis. Preserve the raw JSON/manifest or per-field presence/type flags.

### 17.3. JSON Arrays/Objects and “Having Zero Elements”

A field `items=[]` is an **empty array**, not SQL NULL; whether it is valid depends on the minimum number of line items. An object field missing `items` is structurally missing. A quality rule definition must specify **field path, JSON type, requiredness, and min cardinality**, not just `IS NULL`.

## 18. The First Question When Defining Metrics: What Is the Denominator?

There are three population layers to separate:

1. **Expected source population** per manifest: **14 unique events**.
2. **Observed raw population**: **12 unique events actually present**.
3. **Conditional scope**: for example, **6 events with status FULFILLED** when checking email.

The formulas:

\[
\mathrm{source\_coverage}
=\frac{\mathrm{observed\ unique}}{\mathrm{verified\ expected\ unique}}
=\frac{12}{14}\approx85.7143\%.
\]

\[
\mathrm{customer\_completeness}
=\frac{\mathrm{observed\ with\ normalized\ customer}}
{\mathrm{observed\ unique}}
=\frac{10}{12}\approx83.3333\%.
\]

\[
\mathrm{conditional\_email\_completeness}
=\frac{\mathrm{FULFILLED\ with\ nonblank\ email}}
{\mathrm{known\ FULFILLED}}
=\frac{4}{6}\approx66.6667\%.
\]

\[
\mathrm{decision\_coverage}
=\frac{\mathrm{accepted}+\mathrm{quarantined}}
{\mathrm{observed}}
=\frac{4+8}{12}=100\%.
\]

\[
\mathrm{usable\_vs\_expected}
=\frac{\mathrm{accepted}}
{\mathrm{verified\ expected}}
=\frac{4}{14}\approx28.5714\%.
\]

**100% decision coverage does not prove 100% source coverage.** It only states that every observed event received a decision. Two missing source events cannot be treated like a NULL field in an arrived row.

### 18.1. Denominator = 0 Does Not Automatically Mean 100%

`NULLIF(denominator,0)` prevents division by zero:

```sql
SELECT observed_unique::NUMERIC
       / NULLIF(expected_unique,0)
       AS receipt_ratio
FROM some_metrics;
```

However, a NULL division result when denominator=0 **does not automatically mean `EMPTY_VALID`**. If the manifest verifies that the period had zero expected events and observed is also 0, assign `EMPTY_VALID` per policy; if there is no manifest, assign `UNKNOWN_MANIFEST`; if expected is 0 yet observed>0, it may be `UNEXPECTED_SOURCE`.

## 19. PostgreSQL 15+ SQL: Building the Fixture Tables

The SQL statements from this point forward create **dedicated tables prefixed with `dqnull_*` in a test sandbox/database**. Execution order: **DDL → seed manifest/raw → profiling → views → decisions → facts → reconciliation**. Do not run table creation or inserts on production to “try out examples.”

### 19.1. Source Manifest (Independent Expected Counts)

```sql
CREATE TABLE dqnull_manifest (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    part_id TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_cutoff TIMESTAMPTZ NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,part_id
    ),
    CHECK (expected_unique>=0)
);
```

**The manifest must be verified by the source owner**; do not take `COUNT(raw)` as expected. Without an expected key inventory, you can only determine a **missing count**, not which specific keys are absent.

### 19.2. Raw Unique Events Preserving Nullable Business Fields

```sql
CREATE TABLE dqnull_raw_event (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    status_code TEXT,
    customer_id TEXT,
    contact_email TEXT,
    amount_minor NUMERIC(20,0),
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    )
);
```

`event_id` in the **deduplicated keyed raw** table must be non-null due to the PK. If real ingestion encounters a missing event ID, store it in a **separate landing attempts/quarantine table** with a `delivery_id`, hash, and raw evidence. Do not let a DB constraint silently drop a record that the manifest still expects.

`amount_minor` is an **integer in VND minor units** in this fixture; never compute it with `DOUBLE PRECISION` for financial reconciliation. The event kind scope is `SALE`; policies for refunds may differ.

### 19.3. Decisions and Accepted Fact Output

```sql
CREATE TABLE dqnull_decision (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    rule_version TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    FOREIGN KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ) REFERENCES dqnull_raw_event(
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED'
        AND primary_reason IS NULL)
      OR
      (disposition='QUARANTINED'
        AND primary_reason IS NOT NULL)
    )
);

CREATE TABLE dqnull_fact (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (publication_revision>0)
);
```

`dqnull_fact` in this lesson is only a **candidate accepted output**; it does not prove consumers received the publication or that the source was complete. Use a **reconciliation gate** to ensure the fact table contains no quarantined events and amounts did not change.

## 20. SQL: Seeding Manifest 14 and Raw 12

### 20.1. Manifest: Two Partitions, Each Expected 7

```sql
INSERT INTO dqnull_manifest (
  source_snapshot_id,tenant_id,source_system,
  part_id,expected_unique,
  manifest_closed,manifest_verified,
  source_cutoff,manifest_ref
)
VALUES
('snap-W0-v1','T1','ORDER_API',
 'P0',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1'),
('snap-W0-v1','T1','ORDER_API',
 'P1',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1');
```

### 20.2. Generating 12 Rows with Controlled Errors

```sql
INSERT INTO dqnull_raw_event (
    source_snapshot_id,tenant_id,source_system,
    event_id,part_id,event_kind,status_code,
    customer_id,contact_email,amount_minor,
    event_at,received_at
)
SELECT
    'snap-W0-v1','T1','ORDER_API',
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=6 THEN 'P0' ELSE 'P1' END,
    'SALE',
    CASE
      WHEN i=10 THEN NULL
      WHEN i=11 THEN 'CANCELLED'
      WHEN i IN (2,3,4,7,8,12) THEN 'FULFILLED'
      ELSE 'SUBMITTED'
    END,
    CASE
      WHEN i=3 THEN NULL
      WHEN i=4 THEN '   '
      WHEN i=9 THEN ' C009 '
      ELSE 'C'||LPAD(i::TEXT,3,'0')
    END,
    CASE
      WHEN i=2 THEN 'a@example.test'
      WHEN i=3 THEN 'b@example.test'
      WHEN i=7 THEN '   '
      WHEN i=8 THEN 'c@example.test'
      WHEN i=12 THEN 'd@example.test'
      ELSE NULL
    END,
    CASE
      WHEN i=5 THEN NULL::NUMERIC(20,0)
      WHEN i=6 THEN 0::NUMERIC(20,0)
      WHEN i=8 THEN -500::NUMERIC(20,0)
      ELSE (i*10000)::NUMERIC(20,0)
    END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '30 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
FROM GENERATE_SERIES(1,12) AS g(i);
```

The fixture **contains no duplicate source event IDs**; the raw table represents **12 unique events**. In a real at-least-once system, you need **landing attempts** and must check for **same-ID/same-hash retries** and **same-ID/different-hash conflicts** before building the unique stage. Do not use `DISTINCT ON` to arbitrarily pick one payload when a conflict occurs.

### 20.3. Quick Verification

```sql
SELECT
    part_id,
    COUNT(*) AS observed_unique,
    MIN(event_id) AS first_event,
    MAX(event_id) AS last_event
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY part_id
ORDER BY part_id;
```

Expected:

```text
P0  6  E001  E006
P1  6  E007  E012
```

**The two missing events are missing relative to the expected count**, with no row IDs or amounts in the fixture. Never fabricate IDs E013/E014 for source parity testing if the manifest does not record them.

## 21. SQL: Profiling Missing Fields Before Making Decisions

### 21.1. Classifying Customer Missingness Types

```sql
SELECT
    event_id,
    CASE
      WHEN customer_id IS NULL THEN 'SQL_NULL'
      WHEN BTRIM(customer_id)='' THEN 'BLANK_ONLY'
      ELSE 'PRESENT'
    END AS customer_presence
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

E003=`SQL_NULL`; E004=`BLANK_ONLY`; E009=`PRESENT` after trimming. When hashing or canonicalizing a business identity, preserve the **original bytes** and the normalization rule version so investigators know why whitespace was treated as missing.

### 21.2. TRUE/FALSE/UNKNOWN for Amount

```sql
SELECT
    event_id,
    amount_minor,
    CASE
      WHEN (amount_minor>0) IS TRUE THEN 'TRUE'
      WHEN (amount_minor>0) IS FALSE THEN 'FALSE'
      ELSE 'UNKNOWN'
    END AS amount_positive_truth
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

Expected:

- `E005`: UNKNOWN due to NULL amount.
- `E006,E008`: FALSE.
- Remaining nine events: TRUE.

**Do not record E005's status as FALSE** in the truth-table report; however, the **required amount business rule** will mark it **MISSING_AMOUNT=FAIL** at the decision layer.

### 21.3. Semantic Missingness Overview

```sql
SELECT
    COUNT(*) AS observed_unique,
    COUNT(customer_id) AS customer_sql_not_null,
    COUNT(
      NULLIF(BTRIM(customer_id),'')
    ) AS customer_semantic_present,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(customer_id),'') IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_minor IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS invalid_nonpositive_amount,
    COUNT(*) FILTER (
      WHERE status_code IS NULL
    ) AS missing_status,
    COUNT(*) FILTER (
      WHERE status_code IS NOT NULL
        AND status_code NOT IN (
          'SUBMITTED','FULFILLED'
        )
    ) AS invalid_status
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected `12,11,10,2,1,2,1,1`. These metrics have population **observed unique=12**; the source gap of **2** must be obtained separately from the manifest.

## 22. SQL: A Normalized View and Flags Without Hidden UNKNOWNs

We explicitly define **raw value**, **normalized value**, and **strictly TRUE/FALSE boolean flags**. Each flag is interpreted according to the contract:

- `missing_customer`: SQL NULL or blank-only after trim.
- `missing_status`: SQL NULL.
- `invalid_status`: status present but outside the enum.
- `missing_amount`: SQL NULL.
- `invalid_sale_amount`: amount present but non-positive, for SALE.
- `missing_fulfilled_email`: evaluated only when status is confirmed as FULFILLED.
- `invalid_event_kind`: event outside the fixture's SALE scope.
- `missing_event_time`: missing required timestamp in the fixture.

### 22.1. Shared View Across Multiple Checks

```sql
CREATE VIEW dqnull_flags AS
WITH normalized AS (
  SELECT
      r.*,
      NULLIF(BTRIM(r.customer_id),'')
        AS customer_norm,
      NULLIF(BTRIM(r.contact_email),'')
        AS email_norm
  FROM dqnull_raw_event r
)
SELECT
    n.*,
    (n.customer_norm IS NULL)
      AS missing_customer,
    (n.status_code IS NULL)
      AS missing_status,
    (
      n.status_code IS NOT NULL
      AND n.status_code NOT IN (
        'SUBMITTED','FULFILLED'
      )
    ) AS invalid_status,
    (n.amount_minor IS NULL)
      AS missing_amount,
    (
      n.amount_minor IS NOT NULL
      AND n.event_kind='SALE'
      AND n.amount_minor<=0
    ) AS invalid_sale_amount,
    (
      n.status_code IS NOT DISTINCT FROM 'FULFILLED'
      AND n.email_norm IS NULL
    ) AS missing_fulfilled_email,
    (n.event_kind IS DISTINCT FROM 'SALE')
      AS invalid_event_kind,
    (n.event_at IS NULL)
      AS missing_event_time
FROM normalized n;
```

In PostgreSQL, these flags always evaluate to **TRUE or FALSE** even when some source fields are NULL, thanks to `IS NULL`/`IS NOT DISTINCT FROM` checks and `IS NOT NULL` guards. This pattern must be verified with unit tests covering NULL, blank, and invalid enum cases.

### 22.2. Counting Each Rule Failure Separately

```sql
SELECT
    COUNT(*) AS raw_unique,
    COUNT(*) FILTER (
      WHERE missing_customer
    ) AS missing_customer_n,
    COUNT(*) FILTER (
      WHERE missing_fulfilled_email
    ) AS missing_email_n,
    COUNT(*) FILTER (
      WHERE missing_amount
    ) AS missing_amount_n,
    COUNT(*) FILTER (
      WHERE invalid_sale_amount
    ) AS invalid_amount_n,
    COUNT(*) FILTER (
      WHERE missing_status
    ) AS missing_status_n,
    COUNT(*) FILTER (
      WHERE invalid_status
    ) AS invalid_status_n,
    COUNT(*) FILTER (
      WHERE invalid_event_kind
    ) AS invalid_kind_n,
    COUNT(*) FILTER (
      WHERE missing_event_time
    ) AS missing_event_time_n
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1';
```

Expected:

```text
raw_unique              = 12
missing_customer_n      = 2
missing_email_n         = 2
missing_amount_n        = 1
invalid_amount_n        = 2
missing_status_n        = 1
invalid_status_n        = 1
invalid_kind_n          = 0
missing_event_time_n    = 0
```

Total **2+2+1+2+1+1 = 9 violations**, yet there are **not** 9 distinct failed events: E004 violates two rules. The remaining events violate at most one rule in the fixture.

### 22.3. Asserting Flags Are Definitely Non-NULL

```sql
SELECT COUNT(*) AS unknown_boolean_flags
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1'
  AND (
      missing_customer IS NULL
      OR missing_status IS NULL
      OR invalid_status IS NULL
      OR missing_amount IS NULL
      OR invalid_sale_amount IS NULL
      OR missing_fulfilled_email IS NULL
      OR invalid_event_kind IS NULL
      OR missing_event_time IS NULL
  );
```

Expected **0**. If a new rule adds a nullable operand and forgets a guard, this test catches unintended UNKNOWN flag results. Do not blindly apply `COALESCE(flag,FALSE)` everywhere, as that can mask an unevaluated rule; you must know why an operand is NULL.

## 23. SQL: Prioritizing a Reason While Retaining All Violations

When an event violates multiple rules, two forms of output are needed:

1. **Primary reason** for disposition/quarantine routing.
2. **The full set of all rule violations** for accurate remediation and metrics.

If you only store E004's primary reason `MISSING_CUSTOMER`, a “missing email” report based on primary reasons will count **1 instead of 2**. You must retain per-rule flags or an `event_id,rule_id` table for all violations.

### 23.1. Primary Reason by Approved Business Priority

```sql
CREATE VIEW dqnull_assessed AS
SELECT
    f.*,
    CASE
      WHEN invalid_event_kind
        THEN 'INVALID_EVENT_KIND'
      WHEN missing_event_time
        THEN 'MISSING_EVENT_TIME'
      WHEN missing_status
        THEN 'MISSING_STATUS'
      WHEN invalid_status
        THEN 'INVALID_STATUS'
      WHEN missing_customer
        THEN 'MISSING_CUSTOMER'
      WHEN missing_amount
        THEN 'MISSING_AMOUNT'
      WHEN invalid_sale_amount
        THEN 'INVALID_SALE_AMOUNT'
      WHEN missing_fulfilled_email
        THEN 'MISSING_FULFILLED_EMAIL'
      ELSE NULL
    END AS primary_reason
FROM dqnull_flags f;
```

**Priority ordering is a versioned rule/policy**, not a natural truth-table property. The fixture places `MISSING_CUSTOMER` before `MISSING_FULFILLED_EMAIL`; another consumer might require a different order, which must be owner-approved and versioned so trends do not shift silently.

### 23.2. Counting Primary Outcomes

```sql
SELECT
    COALESCE(
      primary_reason,'ACCEPTED'
    ) AS outcome,
    COUNT(*) AS unique_events
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY 1
ORDER BY 1;
```

Expected:

```text
ACCEPTED                  4
INVALID_SALE_AMOUNT       2
INVALID_STATUS            1
MISSING_AMOUNT            1
MISSING_CUSTOMER          2
MISSING_FULFILLED_EMAIL   1
MISSING_STATUS            1
```

Total = **12**; quarantined events = **8**. The `MISSING_FULFILLED_EMAIL` primary group only includes E007 because E004 also lacks a customer, yet **per-rule** missing email remains 2.

### 23.3. Checking the Accepted List

```sql
SELECT event_id
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1'
  AND primary_reason IS NULL
ORDER BY event_id;
```

Expected **E001, E002, E009, E012**. E001 has a NULL email but is `SUBMITTED`, so it is not quarantined. E009 has outer whitespace on customer, but the normalized key is valid.

## 24. SQL: Recording Decisions Explicitly and Idempotently

```sql
INSERT INTO dqnull_decision (
    source_snapshot_id,tenant_id,source_system,
    event_id,disposition,primary_reason,
    rule_version,decided_at
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,
    CASE
      WHEN primary_reason IS NULL
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END AS disposition,
    primary_reason,
    'dq-null-rules-v1',
    TIMESTAMPTZ '2026-12-10T10:18:00Z'
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1';
```

In the fixture, run this insert **once**. During production replays, do not use `ON CONFLICT DO NOTHING` to silently keep old decisions when **the source or rule version has changed**. You need a **run/revision namespace**, source hash/version, and comparison; same run + same evidence can be an idempotent no-op, whereas same run + different evidence must trigger **`REJECT_CONFLICT`**.

### 24.1. Confirm Decision Coverage

```sql
SELECT
    COUNT(*) AS assessed_unique,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted_unique,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantined_unique
FROM dqnull_decision
WHERE source_snapshot_id='snap-W0-v1';
```

Expected **12,4,8**. Having the right total count does not replace **exact key set comparison**; one missing row and one extra row can still yield the same count.

### 24.2. Reconciling Raw→Decisions by Business Key

```sql
WITH raw_keys AS (
  SELECT tenant_id,source_system,event_id
  FROM dqnull_raw_event
  WHERE source_snapshot_id='snap-W0-v1'
),
decision_keys AS (
  SELECT tenant_id,source_system,event_id
  FROM dqnull_decision
  WHERE source_snapshot_id='snap-W0-v1'
),
diff AS (
  SELECT
    CASE
      WHEN r.event_id IS NULL THEN 'DECISION_WITHOUT_RAW'
      WHEN d.event_id IS NULL THEN 'RAW_WITHOUT_DECISION'
      ELSE 'MATCH'
    END AS result
  FROM raw_keys r FULL OUTER JOIN decision_keys d
    ON d.tenant_id=r.tenant_id
   AND d.source_system=r.source_system
   AND d.event_id=r.event_id
)
SELECT result,COUNT(*) AS business_keys
FROM diff
GROUP BY result ORDER BY result;
```

Expected only **MATCH=12**; 0 missing/extra. Non-null/unique business keys are already enforced in the fixture table; in real-world raw landing, check identity conflicts first.

## 25. SQL: Source Completeness from Manifest, Not from NULL Columns

### 25.1. Denominator Is Verified Expected Partitions

```sql
WITH observed AS (
    SELECT
      source_snapshot_id,tenant_id,
      source_system,part_id,
      COUNT(*) AS observed_unique
    FROM dqnull_raw_event
    WHERE source_snapshot_id='snap-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY
      source_snapshot_id,tenant_id,
      source_system,part_id
)
SELECT
    m.part_id,
    m.expected_unique,
    COALESCE(o.observed_unique,0)
      AS observed_unique,
    m.expected_unique-COALESCE(
      o.observed_unique,0
    ) AS missing_count,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN NULL
      ELSE
        COALESCE(o.observed_unique,0)::NUMERIC
        / NULLIF(m.expected_unique,0)
    END AS source_coverage,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0
        THEN CASE
          WHEN COALESCE(o.observed_unique,0)=0
            THEN 'EMPTY_VALID_REQUIRES_POLICY'
          ELSE 'UNEXPECTED_SOURCE'
        END
      WHEN COALESCE(o.observed_unique,0)
           <>m.expected_unique
        THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
      ELSE 'PASS_SOURCE_COUNT'
    END AS coverage_gate
FROM dqnull_manifest m
LEFT JOIN observed o
  ON o.source_snapshot_id=m.source_snapshot_id
 AND o.tenant_id=m.tenant_id
 AND o.source_system=m.source_system
 AND o.part_id=m.part_id
WHERE m.source_snapshot_id='snap-W0-v1'
ORDER BY m.part_id;
```

Expected:

```text
P0 expected=7 observed=6 missing=1
   coverage=0.857142857... BLOCK_SOURCE_GAP_OR_EXTRA
P1 expected=7 observed=6 missing=1
   coverage=0.857142857... BLOCK_SOURCE_GAP_OR_EXTRA
```

Global `12/14≈85.7143%`. If the manifest contains counts without a key inventory, **“missing=1” is a count discrepancy**, with IDs still unknown. A `LEFT JOIN` starting from the manifest preserves expected partitions even when observed=0.

### 25.2. Finding Partitions Absent from the Manifest

```sql
WITH actual_parts AS (
  SELECT DISTINCT
    source_snapshot_id,tenant_id,
    source_system,part_id
  FROM dqnull_raw_event
  WHERE source_snapshot_id='snap-W0-v1'
)
SELECT r.part_id AS unexpected_part
FROM actual_parts r
LEFT JOIN dqnull_manifest m
  ON m.source_snapshot_id=r.source_snapshot_id
 AND m.tenant_id=r.tenant_id
 AND m.source_system=r.source_system
 AND m.part_id=r.part_id
WHERE m.part_id IS NULL;
```

Expected **0 rows**. If an extra partition or tenant appears, do not ignore it just to keep coverage looking good. **Source completeness** and **field completeness** must be measured in parallel, never substituted for each other.

### 25.3. On-Time and Eventual Completeness Differ

If two additional events arrive after the 10:16Z cutoff, a new source snapshot/version may become eventually complete. However, the observation **as of 10:16** is still missing 2; do not rewrite historical coverage to 100% to hide an SLA breach. Pin `received_at`, manifest version, and as-of time when reporting.

## 26. SQL: Accepted-Only Facts and Null-Safe Reconciliation

### 26.1. Materialize Only Accepted Events

```sql
INSERT INTO dqnull_fact (
    source_snapshot_id,tenant_id,source_system,
    event_id,amount_minor,currency_code,
    publication_revision
)
SELECT
    a.source_snapshot_id,a.tenant_id,
    a.source_system,a.event_id,
    a.amount_minor,'VND',1
FROM dqnull_assessed a
JOIN dqnull_decision d
  ON d.source_snapshot_id=a.source_snapshot_id
 AND d.tenant_id=a.tenant_id
 AND d.source_system=a.source_system
 AND d.event_id=a.event_id
WHERE a.source_snapshot_id='snap-W0-v1'
  AND d.disposition='ACCEPTED';
```

Because acceptance rules guarantee amount is non-NULL and >0 for SALE, `dqnull_fact.amount_minor NOT NULL` holds for the fixture. Production requires **transactions/outbox, rule version, and publication revision**, not just inserting into a fact table and assuming it is published.

### 26.2. Exact Key/Value Parity via FULL OUTER JOIN

```sql
WITH accepted AS (
    SELECT
      a.tenant_id,a.source_system,a.event_id,
      a.amount_minor,'VND'::TEXT AS currency_code
    FROM dqnull_assessed a
    JOIN dqnull_decision d
      ON d.source_snapshot_id=a.source_snapshot_id
     AND d.tenant_id=a.tenant_id
     AND d.source_system=a.source_system
     AND d.event_id=a.event_id
    WHERE a.source_snapshot_id='snap-W0-v1'
      AND d.disposition='ACCEPTED'
),
facts AS (
    SELECT tenant_id,source_system,event_id,
           amount_minor,currency_code
    FROM dqnull_fact
    WHERE source_snapshot_id='snap-W0-v1'
),
diff AS (
    SELECT
      COALESCE(a.event_id,f.event_id) AS event_id,
      CASE
        WHEN a.event_id IS NULL
          THEN 'EXTRA_FACT_KEY'
        WHEN f.event_id IS NULL
          THEN 'MISSING_FACT_KEY'
        WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
          OR a.currency_code IS DISTINCT FROM f.currency_code
          THEN 'VALUE_OR_CURRENCY_MISMATCH'
        ELSE 'MATCH'
      END AS result
    FROM accepted a FULL OUTER JOIN facts f
      ON a.tenant_id=f.tenant_id
     AND a.source_system=f.source_system
     AND a.event_id=f.event_id
)
SELECT result,COUNT(*) AS unique_keys
FROM diff
GROUP BY result
ORDER BY result;
```

Expected **MATCH=4**, with no extra, missing, or mismatched rows. `IS DISTINCT FROM` detects cases where one side has a NULL amount/currency that `<>` would miss. Still, within the accepted scope, **a NULL source amount must already have been blocked earlier**.

### 26.3. Accepted Total Amount Differs from Raw Total Amount

```sql
SELECT
    COUNT(*) AS fact_events,
    SUM(amount_minor) AS fact_amount_vnd_minor
FROM dqnull_fact
WHERE source_snapshot_id='snap-W0-v1'
  AND currency_code='VND';
```

Expected **4 events, 240000 VND** (E001 10000 + E002 20000 + E009 90000 + E012 120000).

**Do not treat 240000 as the authoritative total for the 14 expected source events.** Two events have not arrived and eight quarantined events are unaccepted, so the period's total settlement is **UNKNOWN/BLOCK** if a consumer requires the full population.

## 27. Designing Quality Metrics with Separate Measurement Statuses

A metric table should not contain only `percent_missing`. At a minimum:

```text
metric_id, metric_version
source_snapshot, tenant, source, partition, window
population/grain
numerator, denominator, unknown_count
source_manifest_ref and verification state
normalization/rule/schema/reference version
as_of and finality
measurement_status
quality_status
evidence_ref and owner
```

Example:

| Metric | Numerator | Denominator | Status |
|---|---:|---:|---|
| Source receipt | 12 | 14 | FINAL, **FAIL threshold 100%** |
| Customer present | 10 | 12 | FINAL, 83.333% |
| Amount non-null | 11 | 12 | FINAL, 91.667% |
| Amount positive TRUE | 9 | 12 | FINAL; plus 2 FALSE / 1 UNKNOWN |
| Known valid status | 10 | 12 | FINAL, 83.333% |
| Fulfilled email present | 4 | 6 | FINAL on applicable; status-dependency issues=2 |
| Decision coverage | 12 | 12 | FINAL, 100% |
| Accepted unique | 4 | 12 | FINAL, 33.333% |
| Usable vs expected | 4 | 14 | FINAL, 28.571% |
| Accepted→fact parity | 4 matching keys | 4 accepted | PASS, **does not mean source READY** |

### 27.1. Writing Aggregate SQL That Does Not Hide NULLs

```sql
WITH counts AS (
  SELECT
    COUNT(*)::NUMERIC AS observed,
    COUNT(*) FILTER (
      WHERE NOT missing_customer
    )::NUMERIC AS customer_present,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
    )::NUMERIC AS fulfilled,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
        AND NOT missing_fulfilled_email
    )::NUMERIC AS fulfilled_email_present
  FROM dqnull_flags
  WHERE source_snapshot_id='snap-W0-v1'
)
SELECT
    customer_present,
    observed,
    customer_present/NULLIF(observed,0)
      AS customer_completeness,
    fulfilled_email_present,
    fulfilled,
    fulfilled_email_present/NULLIF(fulfilled,0)
      AS conditional_email_completeness
FROM counts;
```

Expected `10/12` and `4/6`. If `fulfilled=0`, a NULL conditional ratio means **NO_APPLICABLE_POPULATION** per policy—**do not** infer 100% and do not assign FAIL. Record a separate metric status.

### 27.2. “Missing” Metrics Must Separate Reason Layers

A summary table should distinguish:

```text
SOURCE_EVENT_NOT_RECEIVED = 2 expected counts
FIELD_SQL_NULL_CUSTOMER   = 1 observed event
FIELD_BLANK_CUSTOMER      = 1 observed event
FIELD_SQL_NULL_AMOUNT     = 1 observed event
FIELD_BLANK_EMAIL_IF_REQ  = 1 observed event
FIELD_NULL_EMAIL_IF_REQ   = 1 observed event
DEPENDENCY_NULL_STATUS    = 1 observed event
DEPENDENCY_INVALID_STATUS = 1 observed event
```

Do not arbitrarily sum these counts into “9 unique events lost data” because there is **overlap on E004**, and the two source-missing events are not part of the observed set.

## 28. Why UNKNOWN Must Not Be Arbitrarily Replaced with PASS or FAIL

At the **truth-table** layer, preserving UNKNOWN is essential. At the **business decision** layer, the mapping depends on requiredness:

| Situation | Truth/measurement | Business action |
|---|---|---|
| Required amount is NULL | `amount>0 = UNKNOWN` | **MISSING_AMOUNT → QUARANTINE/BLOCK** |
| Optional email is NULL, status SUBMITTED | Email presence FALSE | **ACCEPT** if other rules PASS |
| Required email is NULL, status FULFILLED | Presence FALSE | **MISSING_FULFILLED_EMAIL** |
| Status is NULL | `status='FULFILLED' = UNKNOWN` | **MISSING_STATUS**; do not infer optional |
| Ref lookup has no snapshot | Match count unmeasured | **UNKNOWN_REFERENCE_EVIDENCE**; not PASS |
| Manifest expected is unverified | Denominator UNKNOWN | **UNKNOWN_SOURCE_COMPLETENESS** |
| Collector did not run | Missing observation | **MISSING_MEASUREMENT** |
| Rule error/timeout | No trusted decision | **UNKNOWN_EXECUTION**; block if hard gate |
| Approved correction imputes value | Derived not authoritative | Preserve provenance and require approval |

**Do not write `COALESCE(condition,TRUE)` just to “avoid errors”** if the condition is a hard gate; it can turn UNKNOWN into PASS. Nor should you blindly mark everything FALSE without recording a reason, because remediation may need to distinguish `MISSING` from `INVALID`.

### 28.1. A Rule Engine Needs Multi-State Aggregation

One model:

```text
rule_result:
  PASS
  FAIL
  UNKNOWN
  NOT_APPLICABLE
  NOT_RUN
  ERROR

row_decision:
  ACCEPTED
  QUARANTINED
  PENDING
  BLOCKED

measurement_status:
  FINAL
  PROVISIONAL
  UNKNOWN
  MISSING_MEASUREMENT
```

The same event can have the email rule be `NOT_APPLICABLE` due to status SUBMITTED, while amount/customer rules `PASS`, resulting in ACCEPTED. If status is NULL, the dependency rule `FAIL`s and email applicability is undetermined; do not lump it into NOT_APPLICABLE as if it were known for certain.

## 29. Java 17+: Modeling Three-Valued Logic and SQL-Equivalent Rules

Java uses standard binary booleans and `null` object references, so it **does not natively have SQL 3VL**. When translating business rules into a Java service, explicitly define a truth-value type and avoid `NullPointerException` or treating `null` as false without justification.

The following code **runs standalone on JDK 17**, models the exact 12 events, and asserts:

- `amount>0`: **9 TRUE, 2 FALSE, 1 UNKNOWN**;
- `NOT UNKNOWN = UNKNOWN`;
- Missing customer: **2**;
- FULFILLED: **6**, missing required email: **2**;
- Total rule violations: **9 across 8 quarantined events**;
- Accepted **E001/E002/E009/E012**, accepted total **240000 VND**;
- Source expected 14, observed 12 → gap 2.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class NullThreeValuedQuality {
    enum Truth {
        TRUE, FALSE, UNKNOWN;

        Truth not() {
            return switch (this) {
                case TRUE -> FALSE;
                case FALSE -> TRUE;
                case UNKNOWN -> UNKNOWN;
            };
        }

        Truth and(Truth other) {
            if (this == FALSE || other == FALSE)
                return FALSE;
            if (this == UNKNOWN || other == UNKNOWN)
                return UNKNOWN;
            return TRUE;
        }

        Truth or(Truth other) {
            if (this == TRUE || other == TRUE)
                return TRUE;
            if (this == UNKNOWN || other == UNKNOWN)
                return UNKNOWN;
            return FALSE;
        }
    }

    record Raw(
        String eventId,
        String partition,
        String status,
        String customerId,
        String contactEmail,
        Long amountMinor
    ) {}

    record Result(
        String eventId,
        String disposition,
        String primaryReason,
        List<String> allViolations
    ) {}

    static String normalize(String value) {
        if (value == null) return null;
        String trimmed = value.strip();
        return trimmed.isEmpty() ? null : trimmed;
    }

    static Truth saleAmountPositive(Long amount) {
        if (amount == null) return Truth.UNKNOWN;
        return amount > 0
            ? Truth.TRUE : Truth.FALSE;
    }

    static Result evaluate(Raw r) {
        List<String> reasons = new ArrayList<>();

        // Status is a mandatory dependency.
        if (r.status() == null) {
            reasons.add("MISSING_STATUS");
        } else if (!Set.of(
            "SUBMITTED", "FULFILLED"
        ).contains(r.status())) {
            reasons.add("INVALID_STATUS");
        }

        if (normalize(r.customerId()) == null)
            reasons.add("MISSING_CUSTOMER");

        if (r.amountMinor() == null) {
            reasons.add("MISSING_AMOUNT");
        } else if (r.amountMinor() <= 0) {
            reasons.add("INVALID_SALE_AMOUNT");
        }

        if ("FULFILLED".equals(r.status())
                && normalize(r.contactEmail()) == null) {
            reasons.add("MISSING_FULFILLED_EMAIL");
        }

        String primary = reasons.isEmpty()
            ? null : reasons.get(0);
        String disposition = reasons.isEmpty()
            ? "ACCEPTED" : "QUARANTINED";

        return new Result(
            r.eventId(), disposition, primary,
            List.copyOf(reasons)
        );
    }

    static void must(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Raw> raw = List.of(
            new Raw("E001","P0","SUBMITTED",
                "C001",null,10000L),
            new Raw("E002","P0","FULFILLED",
                "C002","a@example.test",20000L),
            new Raw("E003","P0","FULFILLED",
                null,"b@example.test",30000L),
            new Raw("E004","P0","FULFILLED",
                "   ",null,40000L),
            new Raw("E005","P0","SUBMITTED",
                "C005",null,null),
            new Raw("E006","P0","SUBMITTED",
                "C006",null,0L),
            new Raw("E007","P1","FULFILLED",
                "C007","   ",70000L),
            new Raw("E008","P1","FULFILLED",
                "C008","c@example.test",-500L),
            new Raw("E009","P1","SUBMITTED",
                " C009 ",null,90000L),
            new Raw("E010","P1",null,
                "C010",null,100000L),
            new Raw("E011","P1","CANCELLED",
                "C011",null,110000L),
            new Raw("E012","P1","FULFILLED",
                "C012","d@example.test",120000L)
        );

        int expectedSourceUnique = 14;
        must(raw.size() == 12, "12 observed events");
        must(expectedSourceUnique - raw.size() == 2,
            "2 source events missing by manifest count");

        Truth unknown = saleAmountPositive(null);
        must(unknown == Truth.UNKNOWN,
            "SQL NULL comparison is UNKNOWN");
        must(unknown.not() == Truth.UNKNOWN,
            "NOT UNKNOWN = UNKNOWN");
        must(Truth.FALSE.and(Truth.UNKNOWN)
            == Truth.FALSE, "FALSE AND UNKNOWN");
        must(Truth.TRUE.and(Truth.UNKNOWN)
            == Truth.UNKNOWN, "TRUE AND UNKNOWN");
        must(Truth.TRUE.or(Truth.UNKNOWN)
            == Truth.TRUE, "TRUE OR UNKNOWN");
        must(Truth.FALSE.or(Truth.UNKNOWN)
            == Truth.UNKNOWN, "FALSE OR UNKNOWN");

        long positiveTrue = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.TRUE
        ).count();
        long positiveFalse = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.FALSE
        ).count();
        long positiveUnknown = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.UNKNOWN
        ).count();

        must(positiveTrue == 9,
            "9 positive amount TRUE");
        must(positiveFalse == 2,
            "2 nonpositive amount FALSE");
        must(positiveUnknown == 1,
            "1 missing amount UNKNOWN");

        long customerMissing = raw.stream().filter(
            r -> normalize(r.customerId()) == null
        ).count();
        long fulfilled = raw.stream().filter(
            r -> "FULFILLED".equals(r.status())
        ).count();
        long requiredEmailMissing = raw.stream().filter(
            r -> "FULFILLED".equals(r.status())
              && normalize(r.contactEmail()) == null
        ).count();

        must(customerMissing == 2,
            "two missing normalized customers");
        must(fulfilled == 6,
            "six fulfilled events");
        must(requiredEmailMissing == 2,
            "two required emails missing");

        List<Result> results = raw.stream()
            .map(NullThreeValuedQuality::evaluate)
            .toList();

        long accepted = results.stream().filter(
            r -> r.disposition().equals("ACCEPTED")
        ).count();
        long quarantined = results.stream().filter(
            r -> r.disposition().equals("QUARANTINED")
        ).count();
        long violations = results.stream()
            .mapToLong(r -> r.allViolations().size())
            .sum();

        must(accepted == 4, "four accepted events");
        must(quarantined == 8,
            "eight quarantined events");
        must(violations == 9,
            "nine rule violation occurrences");

        Map<String,Raw> rawById = raw.stream()
            .collect(Collectors.toMap(
                Raw::eventId, r -> r
            ));

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        List<String> acceptedIds = new ArrayList<>();
        for (Result result : results) {
            if (result.disposition().equals("ACCEPTED")) {
                Raw r = rawById.get(result.eventId());
                acceptedIds.add(result.eventId());
                acceptedAmount = acceptedAmount.add(
                    BigDecimal.valueOf(r.amountMinor())
                );
            }
        }

        must(acceptedIds.equals(
            List.of("E001","E002","E009","E012")
        ), "accepted identities match SQL");
        must(acceptedAmount.compareTo(
            new BigDecimal("240000")
        ) == 0, "accepted amount = 240000 VND");

        Map<String,Long> primaryCounts =
            results.stream().filter(
                r -> r.primaryReason() != null
            ).collect(Collectors.groupingBy(
                Result::primaryReason,
                TreeMap::new,
                Collectors.counting()
            ));
        must(
            Objects.equals(
                primaryCounts.get("MISSING_CUSTOMER"),2L
            ), "2 primary missing customers"
        );
        must(
            Objects.equals(
                primaryCounts.get("INVALID_SALE_AMOUNT"),2L
            ), "2 primary invalid amounts"
        );
        must(
            Objects.equals(
                primaryCounts.get("MISSING_FULFILLED_EMAIL"),1L
            ), "1 primary email reason; two actual violations"
        );

        System.out.println(
            "Truth amount>0: TRUE="+positiveTrue+
            " FALSE="+positiveFalse+
            " UNKNOWN="+positiveUnknown
        );
        System.out.println(
            "Observed="+raw.size()+
            " Accepted="+accepted+
            " Quarantined="+quarantined+
            " Violations="+violations
        );
        System.out.println(
            "Accepted IDs="+acceptedIds+
            " Amount VND="+acceptedAmount
        );
        System.out.println(
            "PASS: NULL truth, requiredness, "
            + "conditional rules and exact counts"
        );
    }
}
```

### 29.1. Why Must the Simulation Have a Separate Truth Type?

With a nullable `Long amount`, the Java expression `amount > 0` can fail due to **auto-unboxing null**. The code uses `Truth.UNKNOWN` to preserve SQL semantics and decide `MISSING_AMOUNT` separately. In a production system, a richer result type can be used:

```text
ValidationResult:
  rule_id
  outcome: PASS | FAIL | UNKNOWN | NOT_APPLICABLE
  reason_code
  source_snapshot
  normalized_value_ref
  rule_version
  evidence_ref
```

Do not use `Optional.empty()` indiscriminately for **absent JSON key**, **JSON literal null**, **explicit blank**, and **collector not run** if those distinctions matter to the source contract.

### 29.2. Limitations of the Java Fixture

- Java's `String.strip()` and PostgreSQL's `BTRIM()` are not necessarily identical for all Unicode characters. The fixture only uses ASCII spaces, so results match; production must pin a normalization spec and cross-test.
- The Java code treats all events as **SALE**, matching the SQL fixture. REFUND/ADJUSTMENT require a different rule set.
- Neither E010 (NULL status) nor E011 (invalid status) is automatically treated as email-optional; the code records dependency errors and quarantines them.
- The code keeps one `primaryReason` alongside `allViolations`. Production needs an event–rule violations table and source evidence.
- Java does not connect to a database, check raw source hashes/retries, emit real facts/publications, or run transactions/replays.
- Money uses `Long` integer minor units in the model; production must check for overflow, currency/scale, and may use `BigDecimal/BigInteger`.
- The code models `expected=14` as a number from a verified manifest; it does not prove the manifest is authoritative.

## 30. Edge Cases Beyond Simple NULLs

### 30.1. NULL in Composite Keys

If `(tenant_id,source_system,event_id)` is the business key, an `event_id=NULL` makes the entire key **unusable as an authoritative identity**. Do not assign a shared `'UNKNOWN'` to all of them. Landing attempts must retain a separate transport ID and quarantine them; uniqueness checks only run once the key is complete.

### 30.2. NULL in Addition

```sql
SELECT
    10 + NULL::INTEGER AS unknown_sum,
    COALESCE(10 + NULL::INTEGER,0)
      AS imputed_zero;
```

The first expression is NULL; the second is 0, yet **0 is an imputed value**, not a verified calculation result. For amounts, this can severely distort reconciliation.

### 30.3. NULL in String Concatenation

```sql
SELECT
  'C-' || NULL::TEXT AS null_concat,
  CONCAT('C-',NULL::TEXT) AS concat_function;
```

In PostgreSQL, the `||` operator returns NULL if an operand is NULL; the `CONCAT` function handles NULL arguments differently. Do not build a business key by concatenating nullable fields without checking each component: two records could be assigned the same incomplete key.

### 30.4. NULL in Division and Zero Denominators

`numerator / NULLIF(denominator,0)` avoids division-by-zero errors, but a NULL result must carry a **measurement status**, rather than silently filling in 0% or 100%.

### 30.5. NULL in Timestamps

`event_at=NULL` does not mean the event arrived too late. Freshness/latency cannot be computed when event time is missing; emit `MISSING_EVENT_TIME`. If event time is valid yet `received_at` is late, that is timeliness, not a missing field.

### 30.6. NULL and NaN Are Two Separate Issues

For floating-point data, `NaN` is not SQL NULL; how NaN compares and sorts depends on the database. For monetary amounts, use a numeric type with approved scale/precision and domain-validation rules; do not use `IS NULL` as a substitute for full numeric validation.

### 30.7. Upstream Sentinel Values

Sources may send `customer_id='N/A'`, `'UNKNOWN'`, `'-'`, or `-1`. These values **are not SQL NULL**; they require a versioned, source-specific canonical mapping that records the raw value and alerts if sentinels appear outside the contract. A sentinel may be a valid value in another domain.

### 30.8. NULL from a JOIN vs. NULL Inherent in the Source

After a `LEFT JOIN`, a NULL reference field can occur either because **there was no match**, or because a reference row matched yet that reference field is nullable. To distinguish them, check the **non-null reference PK**:

```sql
CASE
  WHEN ref.reference_id IS NULL THEN 'REFERENCE_MISSING'
  WHEN ref.business_field IS NULL THEN 'REFERENCE_FIELD_MISSING'
  ELSE 'REFERENCE_PRESENT'
END
```

Do not just check `ref.business_field IS NULL` and assign every case the same root cause.

## 31. Performance, Safety, and Practical Implementation

### 31.1. Fuse Checks Sharing the Same Population

Instead of running 12 separate `SELECT COUNT(*)` queries over the same snapshot, you can use a single aggregate with multiple `COUNT(*) FILTER (...)` clauses. However, ensure:

- Sufficient columns for every rule, without using an imputed projected field that masks missingness.
- Proper business identity, without counting delivery retries as unique source events.
- Do not fold source-manifest completeness into observed field completeness.
- Do not fold rules **in the UNKNOWN state** into PASS.
- Store metric versions, denominators, and evidence separately.

### 31.2. Normalization Expressions Can Be Materialized

If many rules use `NULLIF(BTRIM(customer_id),'')`, you can create a versioned normalized staging layer with lineage. Never overwrite raw data; when normalization policy changes, run **versioned re-evaluation/replay**. An expression index or partial index can speed up finding blanks, but incurs write overhead and does not replace exact source-level completeness checks.

### 31.3. EXPLAIN Only Measures the Plan, Not Quality

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS
)
SELECT
    COUNT(*) FILTER (
      WHERE customer_norm IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE missing_fulfilled_email
    ) AS missing_required_email
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1';
```

`EXPLAIN ANALYZE` **actually executes the query**; use safe SELECT queries in a sandbox. In production, benchmarking can create load; proper measurement controls and permissions are required. `BUFFERS` reports cache/read blocks and **does not prove that the source manifest or rule semantics are correct**.

### 31.4. Exact Critical Rules Must Not Be Replaced by Sampling

A 1% sample might miss E005 even though a NULL amount is a hard failure. Sampling is appropriate for trend profiling if approved by the owner, **not** as a replacement for consumer-critical source completeness, identity, amount accuracy, privacy, and accepted→fact parity checks.

### 31.5. Monitoring Must Detect “Missing Measurements”

If the quality collector fails to run, an empty metrics table **does not** mean `0 NULL fields`. You need to know the expected evaluation schedule, record `MISSING_MEASUREMENT`, and alert the owner. Do not use `COALESCE(COUNT(failed),0)` over an empty results table to declare all PASS when run evidence is absent.

## 32. Turning SQL Rules into Data Usage Decisions

A pipeline may report:

```text
SOURCE / receipt:
  verified manifest = 14
  observed unique   = 12
  missing by count  = 2
  source readiness  = BLOCK_FULL_COVERAGE

OBSERVED FIELD QUALITY:
  customer missing  = 2/12
  amount NULL       = 1/12
  amount nonpositive= 2/12
  status missing    = 1/12
  status invalid    = 1/12
  FULFILLED email missing = 2/6
  unique failed events = 8/12

DECISION:
  accepted          = 4
  quarantined       = 8
  violations        = 9
  accepted→fact diff= 0 keys/amount/currency

CONSUMER:
  Finance requiring full verified source
  and zero critical unresolved errors = BLOCK
  Any preview must be separately authorized,
  accepted-only, versioned and time-limited
```

**An accepted→fact parity PASS at one stage does not mean the entire source is 100% complete.** Separate consumer contracts, Data Owner/Consumer Owner approvals, and hard security/accuracy gates are required. Do not allow previews if the accepted projection still has mismatches, even when the overall table null rate looks small.

### 32.1. Routing Errors to the Right Place to Fix

| Reason | Owner to investigate | Evidence |
|---|---|---|
| SOURCE_MISSING_COUNT=2 | Source Producer/ingestion owner | Manifest vs observed keys/partition |
| MISSING_CUSTOMER | Source/Business Steward | Raw NULL/blank, source field semantics |
| MISSING_AMOUNT | Source Owner | Raw payload/version |
| INVALID_SALE_AMOUNT | Source Owner + domain owner | Signed amount, event kind |
| MISSING_FULFILLED_EMAIL | Source Producer + business owner | Status, email normalization |
| MISSING_STATUS/INVALID_STATUS | Source Producer | Enum/schema contract/version |
| FACT_KEY_VALUE_MISMATCH | Custodian/data product owner | Raw accepted vs fact multiset |
| UNKNOWN_RULE_EXECUTION | Platform/on-call | Job/run evidence |

Do not delete raw NULLs or arbitrarily replace them with 0 just to “close the issue.” Fix the authoritative source, manage the correction version, re-run rules and facts, and then confirm consumer revision/ACK.

## 33. SQL NULL and Quality Test Suite

| ID | Condition | Expected |
|---|---|---|
| N01 | `NULL=5` | UNKNOWN |
| N02 | `NULL=NULL` | UNKNOWN |
| N03 | `NULL<>NULL` | UNKNOWN |
| N04 | `NULL IS NULL` | TRUE |
| N05 | `NULL IS NOT NULL` | FALSE |
| N06 | `NOT UNKNOWN` | UNKNOWN |
| N07 | `FALSE AND UNKNOWN` | FALSE |
| N08 | `TRUE AND UNKNOWN` | UNKNOWN |
| N09 | `TRUE OR UNKNOWN` | TRUE |
| N10 | `FALSE OR UNKNOWN` | UNKNOWN |
| N11 | `WHERE amount<=0` on fixture | E006,E008; E005 skipped |
| N12 | `amount IS NULL OR amount<=0` | E005,E006,E008 |
| N13 | `= NULL` to find missing values | Fails to find NULL |
| N14 | `IS DISTINCT FROM` with 5/NULL | TRUE |
| N15 | `IS NOT DISTINCT FROM` with NULL/NULL | TRUE |
| N16 | `x NOT IN (10,NULL)` when x=20 | UNKNOWN |
| N17 | Anti-join `NOT EXISTS` | Immune to null in projection |
| N18 | LEFT JOIN with right filter in WHERE | May drop unmatched rows |
| N19 | `CHECK(amount>0)` with NULL | Accepted (UNKNOWN) |
| N20 | `CHECK(amount IS NOT NULL AND amount>0)` | Blocks NULL |
| N21 | `COUNT(*)` on 12 raw events | 12 |
| N22 | `COUNT(customer_id)` | 11 |
| N23 | `COUNT(NULLIF(BTRIM(customer_id),''))` | 10 |
| N24 | customer SQL NULL/blank | 1/1 |
| N25 | email raw nonnull/nonblank | 5/4 |
| N26 | status known valid | 10/12 |
| N27 | status NULL/invalid | 1/1 |
| N28 | fulfilled count | 6 |
| N29 | fulfilled email present/missing | 4/2 |
| N30 | amount>0 TRUE/FALSE/UNKNOWN | 9/2/1 |
| N31 | `BOOL_AND` with TRUE and NULL | May return TRUE, ignoring NULL |
| N32 | `COALESCE(BOOL_AND(...),FALSE)` | Does not fix ignoring NULL |
| N33 | source expected 14/raw 12 | Coverage 85.7143% |
| N34 | manifest P0/P1 expected 7, raw 6 | Gap 1 per partition |
| N35 | unverified manifest | UNKNOWN, not PASS |
| N36 | expected=0/raw=0 verified | EMPTY_VALID per policy |
| N37 | expected>0/raw=0 | BLOCK_SOURCE_MISSING |
| N38 | raw status FULFILLED/email blank | Missing required email |
| N39 | raw status SUBMITTED/email NULL | Optional, no error |
| N40 | status NULL/email NULL | MISSING_STATUS, do not infer optional |
| N41 | status CANCELLED outside enum | INVALID_STATUS |
| N42 | E004 errors customer+email | 2 violations, 1 failed event |
| N43 | Total violations | 9 |
| N44 | Unique quarantined | 8 |
| N45 | Accepted IDs | E001,E002,E009,E012 |
| N46 | Accepted total amount | 240000 VND |
| N47 | Accepted→fact key/value diff | 0 |
| N48 | Accepted count=4 but fact swapped a key | FULL OUTER diff FAIL |
| N49 | Accepted amount NULL on both source/fact | Requiredness FAIL despite null-safe compare “equal” |
| N50 | JSON key absent | `?` FALSE; `->>` SQL NULL |
| N51 | JSON literal null | `?` TRUE; `->>` SQL NULL |
| N52 | JSON literal string `"null"` | Text string, not SQL NULL |
| N53 | String `''` in PostgreSQL | Not automatically SQL NULL |
| N54 | String `'   '` via trim+NULLIF | Semantic missing |
| N55 | Literal NULL status in GROUP BY | One null group |
| N56 | Default PostgreSQL UNIQUE multiple NULLs | May be accepted |
| N57 | `UNIQUE NULLS NOT DISTINCT` | NULLs treated as equal to enforce uniqueness |
| N58 | Source event identity NULL at landing | Preserve raw delivery evidence, do not drop |
| N59 | Collector did not run | MISSING_MEASUREMENT |
| N60 | Rule version changed yet old decision reused | Reject/invalidate cache |
| N61 | Late source events after cutoff | Keep on-time breach, evaluate new eventual |
| N62 | Field normalization Java/SQL Unicode drift | Compatibility test FAIL |
| N63 | Customer reference row absent | Distinguish from raw missing customer |
| N64 | Reference field NULL yet ref row exists | Distinguish from no join match |
| N65 | Critical amount missing yet aggregate sum looks right | BLOCK hard gate |
| N66 | Two missing source events get fabricated IDs | Invalid evidence |
| N67 | E010 status NULL and email NULL | Independent status error, email applicability unknown |
| N68 | Accepted→fact totals match yet keys differ | Reject count/sum-only parity |
| N69 | Empty input `SUM` | SQL NULL, not verified zero source total |
| N70 | Technical query runs successfully yet data invalid | Execution PASS, consumer BLOCK |

Tests **N01–N20** cover SQL logic, **N21–N32** cover aggregates, **N33–N49** cover quality contracts/reconciliation, and **N50–N70** cover JSON, lifecycle, portability, and edge cases. Run real SQL on the fixture and compare **business-key-level expected outputs**, rather than just checking that the query runs without error.

## 34. Worked Practice Exercises

### 34.1. Exercise A — `= NULL` or `IS NULL`?

Write a SQL query to count customer IDs that are actually SQL NULL in the fixture.

**Answer A:**

```sql
SELECT COUNT(*) AS missing_sql_null
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NULL;
```

Expected **1** (E003). `WHERE customer_id=NULL` does not return E003 because the predicate evaluates to UNKNOWN.

### 34.2. Exercise B — Evaluating NOT UNKNOWN

`amount_minor=NULL`. What are the values of `amount_minor>0` and `NOT(amount_minor>0)`?

**Answer B:** Both are **UNKNOWN**. `WHERE NOT (amount_minor>0)` **does not select** the event with a missing amount. To find required-amount errors, check `amount_minor IS NULL OR amount_minor<=0` for SALE.

### 34.3. Exercise C — Reading AND/OR Tables

Evaluate `FALSE AND UNKNOWN`, `TRUE AND UNKNOWN`, `FALSE OR UNKNOWN`, `TRUE OR UNKNOWN`.

**Answer C:** Respectively **FALSE, UNKNOWN, UNKNOWN, TRUE**. UNKNOWN results must not be arbitrarily collapsed to FALSE.

### 34.4. Exercise D — Detecting Blank Customers

There are 12 events; one customer is NULL, one customer is `'   '`. What is `COUNT(customer_id)`, and how many are semantically present?

**Answer D:** `COUNT(customer_id)=11`, `COUNT(NULLIF(BTRIM(customer_id),''))=10`; semantic missing **2/12**, completeness **10/12=83.3333%**. Do not treat whitespace-only as a valid customer.

### 34.5. Exercise E — Optional and Conditional Email

E001 has status SUBMITTED and email NULL. E004 has FULFILLED/email NULL. E007 has FULFILLED/blank email.

**Answer E:** E001 is **not an email error** because it is optional; E004/E007 are **MISSING_FULFILLED_EMAIL**. Across the fixture, 6 FULFILLED, 4 nonblank emails → **4/6=66.6667%** conditional completeness. E010 with NULL status requires a separate dependency error, rather than assuming it is optional.

### 34.6. Exercise F — NULL Status and WHERE Clauses

Does the query `WHERE status_code <> 'FULFILLED'` select E010 with NULL status?

**Answer F:** **No**, because `NULL<>'FULFILLED'` is UNKNOWN. To detect missing status, use `status_code IS NULL`. `IS DISTINCT FROM 'FULFILLED'` returns TRUE for NULL, yet **it should not be used to treat an unknown status as valid**.

### 34.7. Exercise G — The NOT IN Mistake

`x=20`, and a subquery returns the set `(10,NULL)`. What is `x NOT IN (...)`? How do you write a safe anti-join?

**Answer G:** UNKNOWN; `WHERE` drops x=20. Use `NOT EXISTS` with a match condition on non-null verified business keys, or filter and prove null-freeness in the subquery if you still use `NOT IN`.

### 34.8. Exercise H — Nullable CHECK

A table has `CHECK(amount_minor>0)` without `NOT NULL`. Will inserting a NULL amount be rejected?

**Answer H:** No; `CHECK` accepts UNKNOWN. For required amounts, use `NOT NULL` and `CHECK(amount_minor>0)` at the accepted/fact stage. The raw stage should preserve NULL and quarantine with a reason.

### 34.9. Exercise I — Counting TRUE/FALSE/UNKNOWN for Amount

The fixture has 12 amounts: E005 is NULL, E006=0, E008=-500, and the rest are positive.

**Answer I:** `(amount>0)` has TRUE=9, FALSE=2, UNKNOWN=1. Counting only `WHERE amount<=0` finds **2** and misses **1 missing amount**. Total assessed categories **9+2+1=12**.

### 34.10. Exercise J — COALESCE Hiding Errors

An operator creates `clean_amount=COALESCE(amount_minor,0)` and then computes how many times amount was missing on the clean data.

**Answer J:** Missing amount E005 was hidden as 0, so requiredness cannot be measured accurately from the clean data. Keep `raw_amount_minor` and a `was_imputed` flag; compute missingness **before** imputation using the rule/policy version.

### 34.11. Exercise K — Raw/Source Missing vs. Field Missing

A verified source manifest expects 14 events; 12 raw events were observed. Among the 12 events, two have semantically missing customers.

**Answer K:** Source gap **14−12=2 events by count**. Field missing customer **2 out of 12 observed events**. These two error types **are not identical**; do not sum them into “4 missing customers” because the contents of the two unarrived events are unknown.

### 34.12. Exercise L — COUNT(DISTINCT) with NULL

Data `(NULL,NULL,'A','A','B')`. What are `COUNT(*)`, `COUNT(value)`, and `COUNT(DISTINCT value)`?

**Answer L:** **5, 3, 2**. `COUNT(value)` skips the 2 NULLs; `COUNT(DISTINCT)` counts the two distinct non-NULL values A/B. Do not use distinct counts to claim NULL keys are valid.

### 34.13. Exercise M — Absent JSON Key vs. Explicit Null

For `{}` and `{"customer_id":null}`, what does `payload->>'customer_id'` return in both cases? How do you distinguish them?

**Answer M:** Both typically return **SQL NULL** when using `->>`. Use `payload ? 'customer_id'` to check if the key exists; when the key exists with JSON `null`, `JSONB_TYPEOF(payload->'customer_id')='null'`. Store raw evidence when root-cause classification is needed.

### 34.14. Exercise N — 8 Quarantined Events Yet 9 Violations

E004 violates missing customer **and** missing fulfilled email; seven other events each have one violation.

**Answer N:** Distinct failed events **8**, occurrences **9**. Use `COUNT(DISTINCT event_id)` for the failed-event rate; use the event–rule table to report violation counts. `primary_reason` only counts 8 and must not replace full per-rule statistics.

### 34.15. Exercise O — Accepted Set and Amount

Determine the accepted IDs and total VND amount when only SUBMITTED/FULFILLED status, nonblank customer, amount>0, and email required if FULFILLED are allowed.

**Answer O:** Accepted: **E001,E002,E009,E012**. Total **10000+20000+90000+120000=240000 VND**. E009 is valid after trimming. E004 is quarantined despite a positive amount; E005 lacks an amount; E010 lacks a status.

### 34.16. Exercise P — Fact COUNT Matches Accepted COUNT Yet Keys Are Wrong

Accepted has `E001,E002,E009,E012`; fact has `E001,E002,E008,E012`, also four rows.

**Answer P:** `COUNT` matches, yet **E009 is missing from fact** and **E008 is an extra fact**. A `FULL OUTER JOIN` on the business key detects the mismatch; E008 is also an invalid-amount event. The finance/consumer hard gate must **BLOCK**.

### 34.17. Exercise Q — NULL-Safe Equality Is Not Enough for Requiredness

Source amount is NULL; fact amount is also NULL. `source_amount IS NOT DISTINCT FROM fact_amount` is TRUE. Can the amount be considered valid?

**Answer Q:** **No**. Two NULLs compare equal under null-safe comparison, yet the required amount is still missing. Apply `source_amount IS NULL`/`fact_amount IS NULL` and separate business rules before parity checks.

### 34.18. Exercise R — BOOL_AND Defying Expectations

A group has amounts 10, 20, and NULL; what does `BOOL_AND(amount>0)` return in PostgreSQL?

**Answer R:** It can return **TRUE** because the aggregate skips the NULL predicate. An outer `COALESCE(BOOL_AND(...),FALSE)` does not fix this case. Use `BOOL_AND(COALESCE(amount>0,FALSE))` if NULL must fail, or explicitly count TRUE/FALSE/UNKNOWN.

### 34.19. Exercise S — Consumer Terms

Raw→decisions is 12/12, accepted→fact is 4/4 with 0 key/value parity diff; source expected is 14. Finance requires full source and zero critical unresolved errors.

**Answer S:** **Finance BLOCK**. 100% decision coverage and fact parity PASS only mean the received and accepted rows were processed properly. There is still a source gap of 2 and eight quarantined events; full settlement must not be released.

### 34.20. Exercise T — Testing NULL, Blank, and Timing

A collector runs on time yet does not write the customer completeness metric because the source manifest is unverified. The dev team wants `COALESCE(metric_value,1.0)` so the dashboard turns green.

**Answer T:** **Not allowed.** Missing metrics or unknown denominators must carry `UNKNOWN_MANIFEST` or `MISSING_MEASUREMENT` depending on the cause, rather than turning into 100%. Gather manifest/source evidence and re-evaluate under the pinned rule/normalization version; the consumer hard gate still blocks when evidence is insufficient.

## 35. Operational NULL Check Implementation Runbook

1. **Lock the source contract:** dataset, tenant, source, unique event grain, source manifest, expected partitions, window/as-of.
2. **Ingest raw immutably:** preserve SQL NULL, blanks, JSON key presence/type, source attempt/offset/hash.
3. **Verify source completeness:** manifest closed/verified; expected 14 vs observed 12; count-based missing differs from field missing.
4. **Define requiredness:** which fields are required, optional, or conditional; dependent statuses and policy version.
5. **Derive normalized values:** `NULLIF(BTRIM(...),'')` with agreed encoding/whitespace rules; never overwrite raw.
6. **Check truth categories:** TRUE/FALSE/UNKNOWN for predicates with nullable operands.
7. **Check required fields:** explicit `IS NULL`; do not use `=NULL` or negation to detect missingness.
8. **Check conditional fields:** FULFILLED email required; NULL/invalid status is a separate dependency issue.
9. **Guard SQL hazards:** `NOT IN` null, JOIN ON, LEFT JOIN predicate placement, nullable CHECK, COUNT skipping NULL.
10. **Count per-rule failures:** include reason, numerator/denominator, event grain, and scope.
11. **Count distinct failed events:** do not sum overlapping violations as record counts.
12. **Record decisions:** ACCEPTED/QUARANTINED/UNKNOWN with rule version, evidence/ref, and owner.
13. **Check raw→decisions key set:** do not reconcile counts alone.
14. **Materialize accepted facts:** only valid events, with amount/currency/PK constraints.
15. **Check accepted→fact exact parity:** missing/extra keys, values/currencies, and version.
16. **Evaluate consumer readiness:** source completeness, critical validity, timeliness, security, approvals.
17. **Publish scorecard:** source gap, field missing, conditional denom, decision coverage, quarantine unique, FINAL/UNKNOWN metric status.
18. **Investigate and remediate:** source/reference owner, immutable correction, replay with exact source/rule versions.
19. **Regression test:** SQL NULL, blank, sentinel, JSON absent/null, zero denominator, late arrivals, cache/revision.
20. **Monitor the collector:** missing measurements must never be treated as PASS; record audit trail and alert routing.

### 35.1. Fixture Results Report

```text
Dataset/tenant/source : orders_curated / T1 / ORDER_API
Source snapshot        : snap-W0-v1
Manifest               : CLOSED, VERIFIED
Expected source unique : 14
Observed source unique : 12
Source gap             : 2 (one count each in P0/P1)
Source coverage        : 85.7143%

Observed NULL/semantic completeness:
  SQL NULL customer     = 1
  blank-only customer   = 1
  customer missing      = 2 / 12
  amount SQL NULL       = 1 / 12
  amount>0 TRUE/FALSE/U = 9 / 2 / 1
  status missing        = 1
  status invalid enum   = 1
  FULFILLED email       = 4 present / 6 applicable
  missing FULFILLED email = 2

Decision:
  ACCEPTED               = 4
  QUARANTINED            = 8
  total rule violations = 9 on 8 failed events
  primary accepted IDs  = E001,E002,E009,E012

Fact:
  accepted-only keys    = 4
  accepted VND minor    = 240000
  missing/extra/value diff = 0

Readiness:
  technical evaluation  = completed with failures found
  full-source consumer  = BLOCK
  remediation           = source gap + customer/email/
                          status/amount errors
```

## 36. Mistakes to Avoid

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `customer_id=NULL` | Fails to find SQL NULL | `IS NULL` |
| Using `customer_id<>NULL` | UNKNOWN, fails to filter properly | `IS NOT NULL` or null-safe comparison |
| Treating UNKNOWN as FALSE in every rule | Loses root-cause classification | Explicit truth-table and reason |
| `NOT (amount>0)` to also catch missing | Skips NULL amounts | `IS NULL OR <=0` |
| Treating `COUNT(column)` as row count | Skips SQL NULL | `COUNT(*)` + presence metrics |
| Treating blank as SQL NULL in PostgreSQL | Missing customer goes undetected | Normalize per contract |
| Using `COALESCE(amount,0)` before profiling | Hides missing amount | Raw value + imputation provenance |
| Using `COALESCE(condition,TRUE)` | UNKNOWN becomes PASS | Explicit Fail/UNKNOWN policy |
| Using `COUNT(DISTINCT)` instead of completeness | NULLs dropped, duplicates/missing conflated | Measure each dimension separately |
| Assuming `CHECK(amount>0)` blocks NULL | Missing data enters facts | `NOT NULL` and domain CHECK |
| Forgetting `NULL` in `NOT IN` subquery | Wrong anti-join | `NOT EXISTS`/null-free proof |
| Placing right-table filter in WHERE after LEFT JOIN | Drops unmatched rows | Place in ON and check nonnull PK |
| Joining two NULL business keys | Merges entities without identity | Quarantine missing keys |
| Using `IS NOT DISTINCT FROM` instead of requiredness | Two NULLs treated as same | Separate required field check |
| `BOOL_AND` skipping UNKNOWN | Set with missing values still TRUE | Count TRUE/FALSE/UNKNOWN |
| Losing JSON presence/type via `->>` | Cannot distinguish absent vs JSON null | `?` and `JSONB_TYPEOF` |
| Treating string `'null'` as NULL | Domain error | Source-specific sentinel rule |
| Treating zero as missing across all domains | Breaks SALE/REFUND/adjustment | Event-type policy |
| Treating NULL optional email as error | Wrongful quarantine | Conditional requiredness |
| Treating NULL status as valid “not FULFILLED” | Hides dependency issue | MISSING_STATUS |
| Counting E004's two violations as two records | Inflates error rate falsely | Unique event vs violation count |
| Using source rows as expected manifest | Fake 100% completeness | Independent verified manifest |
| Treating two source-missing events as field NULL | Fabricates unarrived records | Separate gap count |
| Source expected=0, observed=0 → automatic 100% ratio | Wrong with unverified manifest | EMPTY_VALID per policy |
| `SUM` on empty group then COALESCE 0 without context | Confuses unreceived feed with zero total | Measurement status/manifest |
| Comparing only fact count to accepted count | Missing/extra keys cancel out | FULL OUTER key/value parity |
| Deleting raw NULLs so the pipeline PASSes | Loses forensic evidence | Immutable raw + quarantine |
| Changing rules/normalization without versioning | Breaks trend comparison and replay | Rule/source version + change approval |
| Query succeeded so data is READY | Bypasses hard gates | Separate execution/quality/readiness |
| Collector did not run, counting 0 failed | Fake green dashboard | Monitor of monitor |
| Automatically treating Java `null` as SQL FALSE | Wrong 3VL and possible NPE | Explicit tri-state/rule result |
| Assuming Java strip and SQL BTRIM match | Unicode drift | Cross-runtime normalization tests |
| Using approximate/sampling instead of hard checks | Misses critical missing/accuracy errors | Exact full-scope checks |
| Failing to pin as-of source cutoff | On-time breach gets erased | Immutable cutoff observation |

## 37. Key Takeaways

**Missing value checks and three-valued logic with NULL** must start by distinguishing **SQL NULL**, blank/sentinel/JSON missingness, optional/conditional fields, and **unarrived source events**. SQL comparisons against NULL typically return **UNKNOWN**, not FALSE; `NOT UNKNOWN` remains UNKNOWN, and `WHERE` only keeps TRUE. `CHECK` can accept UNKNOWN, `NOT IN` with NULL can fail to return expected rows, `LEFT JOIN` can drop unmatched records if a condition is placed in `WHERE`, and `COUNT(column)` skips NULL.

Use **`IS NULL`**, **`NULLIF(BTRIM(...),'')`** when the contract treats blanks as missing, **`IS DISTINCT FROM`** for null-safe diffs, and **`COUNT(*) FILTER (...)`** to classify TRUE/FALSE/UNKNOWN with explicit denominators. Check **requiredness first** and **validity second**; for conditional rules such as “email required if FULFILLED,” **handle NULL/invalid status as a dependency issue** rather than assuming email is optional.

The fixture illustrates **14 expected → 12 raw unique**, where the 12 observed events contain **2 semantically missing customers, 1 NULL amount, 2 nonpositive SALE amounts, 1 NULL status, 1 invalid status, and 2 missing emails across 6 FULFILLED events**. There are **9 rule violation occurrences across 8 unique quarantined events**, only **4 accepted (E001,E002,E009,E012)**, and accepted facts of **240,000 VND** achieve key/value parity. **Clean fact parity does not fix the source gap of 2 or the remaining errors.** A safe Data Quality solution preserves evidence, measures the right denominators, publishes exact rule/source versions, and **never treats UNKNOWN or MISSING_MEASUREMENT as verified valid data**.

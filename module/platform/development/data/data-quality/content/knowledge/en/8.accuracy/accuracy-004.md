# Reconciling Total Amounts, Quantities, and Business KPIs

## Learning Objectives

After this lesson, you can:

1. Explain why **reconciliation** is a key technique for evaluating **accuracy**, yet comparing two systems alone does not automatically prove either matches reality.
2. Clearly define **authoritative source, scope, grain, business keys, period, and data version**, along with conventions for amounts, currency, transaction status, and rounding.
3. Perform **three-tier reconciliation**: per transaction key, aggregate totals/quantities by group, and **business KPIs**.
4. Classify discrepancies: **missing, unexpected, duplicate keys, value mismatch, currency mismatch, status mismatch, formula error, and timing mismatch**.
5. Write **PostgreSQL** queries using `FULL OUTER JOIN`, `COUNT`, `SUM`, and `GROUP BY` to accurately measure counts and monetary deltas while avoiding `NULL` traps, join fan-out, and floating-point arithmetic.
6. Use **Java 17** to compare records by key and compute exact monetary discrepancies using integer minor units.
7. Design control thresholds and workflows for investigation, quarantine, backfill, and pipeline quality monitoring.

## 1. What Is Reconciliation and How Does It Relate to Accuracy?

In the **DATA_QUALITY** module, data must be evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. A field `amount_vnd = 200000` can have the right `BIGINT` type, be non-negative, and pass format rules, yet **still be wrong** if the actual transaction was recorded as 220,000 VND.

**Reconciliation** is the process of comparing the same subject or metric across two or more datasets under an **explicit comparison contract**, in order to detect and quantify mismatches.

Example:

- Source: the business system's authoritative payment ledger/journal.
- Target: a settlement reporting table after a pipeline of ingestion, cleansing, deduplication, and aggregation.
- Question: **For settlement period D, every settlement ID must appear exactly once in the target, and its amount must match the source document.**

Reconciliation reveals **inconsistencies against an authoritative source**. However, call it **accuracy** evidence only when the reference source is genuinely authoritative, independently verifiable, and semantically aligned. Two systems receiving the same wrong amount from a shared upstream can **match completely** and still be inaccurate relative to reality.

### 1.1. Distinguishing Quality Dimensions During Reconciliation

| Dimension | Question | Typical Check |
|---|---|---|
| **Completeness** | Are all expected IDs and attributes present? | Anti-join source ID list against target |
| **Validity** | Do values fall within domains and follow rules? | `amount_minor >= 0` if business requires; `currency` in allowed codes |
| **Accuracy** | Do values match authoritative source evidence? | Compare recorded amount, quantity, tax, fee, and status |
| **Consistency** | Do representations obey shared constraints? | `SETTLED` status paired with a valid settlement reference |
| **Uniqueness** | Does a logical key appear more times than allowed? | Check `settlement_id` uniqueness at the required grain |
| **Timeliness** | Does accurate data arrive and publish on time? | Compare event time, ingest time, and publication cutoff |

Total-amount reconciliation directly relates to accuracy, yet trustworthy conclusions require **completeness, uniqueness, and timeliness checks as well**. Matching totals do not guarantee every transaction is right.

## 2. Three Reconciliation Tiers: Key, Aggregate, and KPI

### 2.1. Tier 1 — Record/Key-Level Reconciliation

Pair **each logical business unit** from source and target using approved keys:

- ID present in source but absent in target → `MISSING_IN_TARGET`.
- ID present in target but absent from valid source list → `UNEXPECTED_IN_TARGET`.
- Present on both sides with different amounts → `AMOUNT_MISMATCH`.
- Present on both sides with different currencies → `CURRENCY_MISMATCH`.
- Present on both sides with all required attributes matching → `MATCH`.

This tier tells you **which exact transactions are affected** and supports targeted repair/backfill. If duplicates exist on either side, check **uniqueness before joining**; otherwise 1-to-n or n-to-m joins multiply rows and fabricate discrepancies.

### 2.2. Tier 2 — Aggregate-Level Reconciliation

Compute identical totals on both sides over **the exact same population and conventions**, e.g.:

- `COUNT(*)` of records after confirming one row per ID.
- `COUNT(DISTINCT settlement_id)` for distinct settlement IDs when tracking grain.
- `SUM(amount_minor)` total amounts grouped by **currency, source, period, and status**.
- `SUM(quantity)` total item units; never substitute `COUNT(*)` if one row represents multiple units.

This tier spots discrepancies quickly with less data. However, positive and negative discrepancies can **cancel out**; hence aggregate-level checks **cannot replace** key-level reconciliation.

### 2.3. Tier 3 — Semantic/KPI-Level Reconciliation

Even with identical input data, KPI formulas can diverge:

- Does gross revenue include cancelled transactions?
- Are refunds subtracted on the refund date or the original payment date?
- Are fees deducted before or after VAT?
- Does conversion rate count orders, payment transactions, or distinct customers?
- Are values reported as **gross**, **net**, collected cash, or settled cash?

KPI reconciliation requires a **metric contract** and reconciliation of constituent components. A KPI hitting the expected total can mask **errors within individual components**.

### 2.4. When to Use Each Tier

| Scenario | Priority Tier | Supporting Evidence |
|---|---|---|
| Cash posting or settlement | **Key-level + aggregate + KPI** | Independent authoritative source, keys, and document trail |
| Near-real-time transaction dashboard | Aggregate by window, drill down to key-level on anomaly | Watermark, timestamps, source–target lag |
| Retail order reporting | Order/unit counts by source and status, revenue KPIs | Definitions for cancellations, refunds, fees, and currency |
| Investigating a recent job deployment bug | Aggregate first, key-level drill-down next | Pre/post-deploy baseline and frozen snapshot |

## 3. Locking Measurement Conditions Before Running SQL

A discrepancy figure is hard to explain without a **reconciliation contract**.

### 3.1. Authoritative Source (*Source of Truth*)

An authoritative source may be:

- A payment ledger reconciled against bank statements.
- A manifest or immutable event log of the originating system.
- A governed and approved product catalog.
- An audited business table with explicit effective timestamps.

A table named `raw` is not automatically the authoritative source; raw may have dropped events **prior to ingestion**. The chosen source needs **clear ownership, verification mechanisms, and defined accountability**.

If the source itself is faulty or unfinalized, the result may be **UNKNOWN / SOURCE_NOT_READY**, rather than automatically marking the target wrong or right.

### 3.2. Grain and Keys

Suppose one order can have **multiple payment transactions**, and one transaction can have **multiple settlements**.

- `order_id` is insufficient for reconciling individual payments.
- `payment_id` may be insufficient for reconciling partial settlements.
- `settlement_id` or `(source_system, settlement_id)` is better suited if **the source contract specifies each settlement as a unique unit**.

In this lesson, the illustrative logical key is **`(source_system, settlement_date, settlement_id)`**, assuming one settlement ID has at most one `POSTED` record per source and settlement date. If a real system uses a key stable across dates, adapt the contract; **do not add date to the key merely to hide events posted to the wrong period**.

### 3.3. Scope and Timing

Specify explicitly:

- **Business period:** e.g., `settlement_date = 2026-12-09`, in timezone `Asia/Ho_Chi_Minh`.
- **Status:** only finalized `POSTED` settlements, excluding `PENDING` or `CANCELLED`.
- **Snapshots:** source and target at **aligned versions** or cutoffs allowing sufficient sync time.
- **Late-arriving events:** until when is backfill permitted for a period, and how are updates published afterward?
- **Mutable fields:** do edits/cancellations/reversals have separate history or update in place?
- **Cross-table rules:** do both share identical definitions for money and `POSTED` status?

**Comparing snapshot A at 00:30 against snapshot B at 01:45** can produce false missing-record alerts simply because the two systems have not converged yet. However, do not wait indefinitely and mask timeliness SLO violations.

### 3.4. Currency, Units, Sign, and Rounding

A solid monetary contract should specify:

| Attribute | Example | Risk |
|---|---|---|
| `currency` | `VND`, `USD`, `JPY` | Summing different currencies is meaningless |
| Storage unit | **Minor unit** of the currency | 100 could be 100 VND or 1 USD (100 cents) |
| Numeric type | `BIGINT`/Java `BigInteger`, or `NUMERIC`/`BigDecimal` | Float/double are unsuitable for exact monetary comparisons |
| Sign convention | SALE positive, REFUND stored as absolute value then subtracted in KPIs | Double-negative or adding refunds instead of subtracting |
| Fee/tax rules | Fees in separate column, tax pre/post discount | Same label "revenue" with different formulas |
| Rounding level | Round per line, per payment, or after summation | Totals can diverge due to rounding order |
| FX rate date | Exchange rate at posting date vs. order date | Discrepancies when converting across currencies |

In the SQL examples, `amount_minor BIGINT` for **VND** represents **whole dong**; this is a lesson assumption. For USD, the minor unit is typically cents and requires its own convention. **Never add distinct currencies together** and call the result a meaningful monetary amount.

## 4. Running Example: Equal Counts Yet Wrong Transactions

Authoritative source and target table cover **Dec 9, 2026**, source `GATEWAY_A`, currency `VND`, status `POSTED`. One row represents one settlement ID.

| settlement_id | Source (VND) | Target (VND) | Outcome |
|---|---:|---:|---|
| P001 | 100,000 | 100,000 | MATCH |
| P002 | 200,000 | 180,000 | AMOUNT_MISMATCH |
| P003 | 50,000 | *Missing* | MISSING_IN_TARGET |
| P004 | 40,000 | 40,000 | MATCH |
| P005 | *Missing* | 30,000 | UNEXPECTED_IN_TARGET |
| **Total** | **390,000** | **350,000** | **-40,000** |

Notice:

- **Source ID count = 4**, **target ID count = 4**. A simple count check reports *equal*, even though one ID is missing and one ID is extra.
- **Source total = 390,000 VND**, **target total = 350,000 VND**, signed delta under convention `target − source = −40,000 VND`.
- Discrepancy breakdown:
  - Missing P003: **−50,000**.
  - P002 under-recorded by 20,000: **−20,000**.
  - Extra P005: **+30,000**.
  - Total: **−50,000 − 20,000 + 30,000 = −40,000 VND**.
- Sum of per-error absolute discrepancies is **100,000 VND** (50,000 + 20,000 + 30,000). This differs from \(|−40,000| = 40,000\) because opposing errors partially offset.

Therefore, a report should show **signed net delta**, **sum of absolute deltas**, **error ID count**, and **cause breakdown**. Never treat the 40,000 VND discrepancy as **confirmed financial loss**; it is a data discrepancy between two datasets, while real impact requires investigation.

### 4.1. Even Equal Totals Can Still Be Wrong

Suppose the source has two transactions A = 100,000 and B = 200,000, while the target has A = 120,000 and B = 180,000. Both totals equal **300,000** and both transaction counts equal **2**, yet **both transactions are wrong**.

Hence, **aggregate reconciliation PASS does not imply record reconciliation PASS**. Keep a key-level matching layer for critical data per approved policy.

## 5. Standard Reconciliation Workflow

~~~mermaid
flowchart LR
    A["Define business logic, grain, and authoritative source"] --> B["Pin period, snapshot, cutoff"]
    B --> C["Preflight: keys, NULLs, duplicates, currency, status"]
    C --> D["Key-level reconciliation"]
    D --> E["Count and amount reconciliation by group"]
    E --> F["KPI formula and component reconciliation"]
    F --> G{"Discrepancy found?"}
    G -->|"No"| H["Log evidence, status PASS"]
    G -->|"Yes"| I["Classify missing/extra/amount/formula errors"]
    I --> J["Isolate scope, alert, quarantine by risk"]
    J --> K["Fix source or idempotent backfill"]
    K --> L["Re-measure, store before/after versions"]
    L --> D
~~~

**Preflight checks are mandatory.** If one side has two rows for the same key, `FULL OUTER JOIN` can return unexpected extra rows, multiplying discrepancies and corrupting numbers. If currencies mismatch, never subtract USD from VND as same-unit numbers.

## 6. PostgreSQL Practice: Building Sample Data

The following examples use PostgreSQL and **session-local temporary tables**, creating no permanent objects or files in the learning material. In production pipelines, tables have dedicated schemas/types and access policies rather than sample data.

### 6.1. Source and Target Tables

~~~sql
CREATE TEMP TABLE ledger_settlements (
    source_system   TEXT,
    settlement_date DATE,
    settlement_id   TEXT,
    currency        TEXT,
    amount_minor    BIGINT,
    status          TEXT
);

CREATE TEMP TABLE mart_settlements (
    source_system   TEXT,
    settlement_date DATE,
    settlement_id   TEXT,
    currency        TEXT,
    amount_minor    BIGINT,
    status          TEXT
);

INSERT INTO ledger_settlements VALUES
 ('GATEWAY_A', DATE '2026-12-09', 'P001', 'VND', 100000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P002', 'VND', 200000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P003', 'VND',  50000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P004', 'VND',  40000, 'POSTED');

INSERT INTO mart_settlements VALUES
 ('GATEWAY_A', DATE '2026-12-09', 'P001', 'VND', 100000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P002', 'VND', 180000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P004', 'VND',  40000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P005', 'VND',  30000, 'POSTED');
~~~

**Assumptions:** both sets are frozen at aligned snapshots, the ledger is finalized, and the contract specifies exactly **one POSTED row per key**. Because the example temp tables have no unique constraint, the preflight step below must confirm key cleanliness before matching.

### 6.2. Preflight: Checking Whether Data Is Comparable

~~~sql
WITH rows_to_check AS (
    SELECT 'SOURCE' AS side, source_system, settlement_date,
           settlement_id, currency, amount_minor, status
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'

    UNION ALL

    SELECT 'TARGET' AS side, source_system, settlement_date,
           settlement_id, currency, amount_minor, status
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
)
SELECT
    side,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR settlement_id IS NULL OR BTRIM(settlement_id) = ''
           OR settlement_date IS NULL
    ) AS missing_key_rows,
    COUNT(*) FILTER (WHERE currency IS NULL
                         OR currency NOT IN ('VND','USD'))
        AS invalid_currency_rows,
    COUNT(*) FILTER (WHERE amount_minor IS NULL)
        AS missing_amount_rows,
    COUNT(*) FILTER (WHERE status IS DISTINCT FROM 'POSTED')
        AS non_posted_or_missing_status
FROM rows_to_check
GROUP BY side
ORDER BY side;
~~~

In the example contract, amount, currency, or status error groups must be resolved **before concluding accuracy**. If valid negative refund transactions or additional currencies exist, extend the rules; never treat `amount_minor < 0` as an error by default across every table.

Check **duplicate keys** on each side separately:

~~~sql
WITH all_keys AS (
    SELECT 'SOURCE' AS side, source_system,
           settlement_date, settlement_id
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'

    UNION ALL

    SELECT 'TARGET' AS side, source_system,
           settlement_date, settlement_id
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
)
SELECT
    side, source_system, settlement_date, settlement_id,
    COUNT(*) AS copies
FROM all_keys
GROUP BY side, source_system, settlement_date, settlement_id
HAVING COUNT(*) > 1
ORDER BY side, copies DESC;
~~~

**The example expects zero rows returned.** If duplicates exist, stop drawing conclusions from a 1-to-1 join; investigate replays, versions, partial settlements, or an under-specified key. Never pick an arbitrary row to make results look clean.

A source with zero rows in both sets will also fail to appear in the query. Maintain an **expected-source registry/manifest** and finalization state to know which sources should have data; never assume 0 rows equals 100% accurate.

## 7. PostgreSQL: Key-Level Reconciliation Using FULL OUTER JOIN

Once preflight confirms complete keys and no duplicates on either side, use `FULL OUTER JOIN` to preserve records both **missing in target** and **unexpected in target**.

~~~sql
WITH src AS (
    SELECT source_system, settlement_date, settlement_id,
           currency, amount_minor
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
),
dst AS (
    SELECT source_system, settlement_date, settlement_id,
           currency, amount_minor
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
),
paired AS (
    SELECT
        COALESCE(s.source_system, d.source_system) AS source_system,
        COALESCE(s.settlement_date, d.settlement_date)
            AS settlement_date,
        COALESCE(s.settlement_id, d.settlement_id) AS settlement_id,
        s.currency AS source_currency,
        d.currency AS target_currency,
        s.amount_minor AS source_amount_minor,
        d.amount_minor AS target_amount_minor,
        CASE
            WHEN s.settlement_id IS NULL THEN 'UNEXPECTED_IN_TARGET'
            WHEN d.settlement_id IS NULL THEN 'MISSING_IN_TARGET'
            WHEN s.currency IS DISTINCT FROM d.currency
                THEN 'CURRENCY_MISMATCH'
            WHEN s.amount_minor IS DISTINCT FROM d.amount_minor
                THEN 'AMOUNT_MISMATCH'
            ELSE 'MATCH'
        END AS reconciliation_status,
        CASE
            WHEN s.settlement_id IS NOT NULL
             AND d.settlement_id IS NOT NULL
             AND s.currency IS DISTINCT FROM d.currency
                THEN NULL
            ELSE
                COALESCE(d.amount_minor::numeric, 0)
                - COALESCE(s.amount_minor::numeric, 0)
        END AS target_minus_source_minor
    FROM src AS s
    FULL OUTER JOIN dst AS d
      ON d.source_system = s.source_system
     AND d.settlement_date = s.settlement_date
     AND d.settlement_id = s.settlement_id
)
SELECT *
FROM paired
ORDER BY source_system, settlement_date, settlement_id;
~~~

**Expected output:**

| ID | Status | Target − Source Delta (VND) |
|---|---|---:|
| P001 | MATCH | 0 |
| P002 | AMOUNT_MISMATCH | −20,000 |
| P003 | MISSING_IN_TARGET | −50,000 |
| P004 | MATCH | 0 |
| P005 | UNEXPECTED_IN_TARGET | +30,000 |

Notes:

- `FULL OUTER JOIN` is essential because `INNER JOIN` keeps only keys present on **both** sides and drops P003/P005 — the exact two cases needing investigation most.
- `COALESCE` is used solely to **display the delta for a key absent on one side** under a clear convention, **never to turn a real record's NULL amount into a valid 0**. Preflight must ensure `amount_minor` is populated before reconciling amounts.
- For `CURRENCY_MISMATCH`, the monetary delta is set to **NULL**: never subtract amounts in two different currencies without an approved conversion policy.
- If a settlement is recorded under the wrong `settlement_date`, it appears as **missing on the right date** and possibly **extra on another date**. Investigate across periods rather than double-backfilling.
- A single key can have multiple defects; this query prioritizes **one primary status**. Real systems should store separate error flags so invalid status or missing currency is not hidden.

### 7.1. Summarizing Error Counts and Deltas by Category

Reuse the `src`, `dst`, and `paired` CTEs from Section 7 and replace the final `SELECT` with:

~~~sql
SELECT
    reconciliation_status,
    COUNT(*) AS affected_keys,
    SUM(target_minus_source_minor) AS signed_delta_minor,
    SUM(ABS(target_minus_source_minor)) AS absolute_delta_minor
FROM paired
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
~~~

With the sample data:

- `MATCH`: **2 keys**.
- `AMOUNT_MISMATCH`: **1 key**, delta **−20,000**.
- `MISSING_IN_TARGET`: **1 key**, delta **−50,000**.
- `UNEXPECTED_IN_TARGET`: **1 key**, delta **+30,000**.
- Total signed delta = **−40,000**; total absolute delta = **100,000**.

If currency errors occur, `SUM(target_minus_source_minor)` will **ignore NULL** for those keys. Thus never treat the computed delta sum as **complete** when `CURRENCY_MISMATCH` exists; report the count of uncompared currency keys and handle them separately.

## 8. PostgreSQL: Count and Total Amount Reconciliation by Group

Aggregate reconciliation is fast and useful for checking **date × source × currency** before drilling down to IDs.

~~~sql
WITH src AS (
    SELECT source_system, settlement_date, currency,
           COUNT(*) AS source_rows,
           SUM(amount_minor::numeric) AS source_total_minor
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
    GROUP BY source_system, settlement_date, currency
),
dst AS (
    SELECT source_system, settlement_date, currency,
           COUNT(*) AS target_rows,
           SUM(amount_minor::numeric) AS target_total_minor
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
    GROUP BY source_system, settlement_date, currency
)
SELECT
    COALESCE(s.source_system, d.source_system) AS source_system,
    COALESCE(s.settlement_date, d.settlement_date)
        AS settlement_date,
    COALESCE(s.currency, d.currency) AS currency,
    COALESCE(s.source_rows, 0) AS source_rows,
    COALESCE(d.target_rows, 0) AS target_rows,
    COALESCE(d.target_rows, 0)
        - COALESCE(s.source_rows, 0) AS count_delta,
    COALESCE(s.source_total_minor, 0) AS source_total_minor,
    COALESCE(d.target_total_minor, 0) AS target_total_minor,
    COALESCE(d.target_total_minor, 0)
        - COALESCE(s.source_total_minor, 0) AS amount_delta_minor
FROM src AS s
FULL OUTER JOIN dst AS d
  ON d.source_system = s.source_system
 AND d.settlement_date = s.settlement_date
 AND d.currency = s.currency
ORDER BY source_system, settlement_date, currency;
~~~

Output for group `GATEWAY_A / 2026-12-09 / VND`:

~~~text
source_rows         = 4
target_rows         = 4
count_delta         = 0
source_total_minor  = 390000
target_total_minor  = 350000
amount_delta_minor  = -40000
~~~

**Two mistakes to avoid:**

1. `COUNT(*)` means **physical row count**. It equals logical settlement count only when preflight proves **exactly one row per key**; otherwise measure duplicates and distinct ID counts separately.
2. Use `SUM(amount_minor::numeric)` in PostgreSQL to avoid smaller integer overflow during summation. In application code, never use `double` to sum money and compare with strict equality.

### 8.1. Why Not Compare One Total Across Multiple Currencies?

If you have 100 USD and 100,000 VND, `SUM(amount)` produces 100,100 — **unitless** and impossible to reconcile against a ledger. Always compare per **currency**, or convert using an authoritative FX rate with an approved effective date and rounding policy.

A currency conversion may involve **two ledger legs**, each in a different currency. To audit properly, reconcile each leg and the FX rate per accounting semantics rather than summing raw units.

### 8.2. Equal Totals Can Mask Opposing Errors

Source: A = 100,000, B = 200,000. Target: A = 120,000, B = 180,000.

~~~text
COUNT source = COUNT target = 2
SUM source   = SUM target   = 300000
A delta = +20000; B delta = -20000
SUM signed delta = 0
SUM absolute delta = 40000
~~~

Therefore, set two guardrails:

- **Aggregate balance:** net monetary discrepancy below an approved threshold.
- **Key-level exception count:** count of mismatched/missing/unexpected keys equal to 0 or within materiality policy.

A total check alone is insufficient to declare data accurate.

## 9. Why 1-to-n Joins Easily Corrupt Monetary Amounts

Suppose the payments table has one row:

~~~text
payment_id = P100
amount_vnd = 100000
~~~

The product details table has **3 rows** belonging to payment P100. If you run:

~~~sql
SELECT SUM(p.amount_vnd)
FROM payments AS p
JOIN order_items AS i
  ON i.payment_id = p.payment_id;
~~~

then payment P100's amount gets summed **3 times**, yielding **300,000** instead of **100,000**.

**The fix depends on the KPI's grain:**

- If measuring total payment amount: read directly from `payments` (already one row per payment), **without joining into items** just to filter attributes.
- If filtering for payments with at least one qualifying item, use `EXISTS` to check existence without multiplying payments:

~~~sql
SELECT SUM(p.amount_vnd::numeric) AS total_amount
FROM payments AS p
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.payment_id = p.payment_id
      AND i.item_status = 'FULFILLED'
);
~~~

- If allocating money across individual products, define an **allocation rule** by quantity, price, discount, or line item. Never divide evenly unless the business approves it.

**Lesson:** before applying `SUM` after a `JOIN`, prove that the join **preserves grain**, or explicitly aggregate/allocate to the proper grain.

### 9.1. `SUM(DISTINCT amount)` Does Not Fix Fan-Out

A dangerous "workaround" is:

~~~sql
SELECT SUM(DISTINCT p.amount_vnd)
FROM payments AS p
JOIN order_items AS i ON i.payment_id = p.payment_id;
~~~

If two distinct transactions both have amount 100,000, `SUM(DISTINCT amount_vnd)` adds 100,000 **only once**. `DISTINCT` on **monetary value** is not equivalent to deduplicating on **transaction key**.

### 9.2. Normalizing Keys Before Joining

Situations that cause false mismatches:

- IDs with whitespace or differing letter case.
- Two sources using different ID namespaces.
- Account numbers losing leading zeros due to numeric storage.
- Source and target business dates in different timezones.
- `NULL` in a key preventing matching even when other columns suggest the same entity.

Maintain an **audited mapping table** or key normalization contract before reconciling. Never blindly `TRIM`, change case, or cast every key unless the contract permits it — doing so can merge two genuinely distinct IDs.

## 10. KPI Reconciliation: Agree on Meaning Before Agreeing on Numbers

In revenue reporting, the same name `net_revenue` can be computed under many formulas. An illustrative rule:

\[
\text{NetCollected}_{D,c}
= \text{SettledSales}_{D,c}
- \text{SettledRefunds}_{D,c}
- \text{SettledFees}_{D,c}
\]

Where:

- \(D\): settlement date per contract.
- \(c\): currency; each currency must be computed separately.
- `SettledSales`: **settled** sales amount, excluding cancellations.
- `SettledRefunds`: refunds **settled within the period**, recorded as positive values for subtraction.
- `SettledFees`: fees **posted within the period**, recorded as positive values for subtraction.
- VAT, chargebacks, adjustments, and other taxes **are excluded from this illustrative formula**; if required by the business, bump the KPI definition version.

Do not generalize this formula as a universal accounting rule. It is an **example metric contract** requiring business-owner approval.

### 10.1. Reconcile Individual Components Before the Final KPI

Suppose:

| Component (VND) | Authoritative Source | Report | Discrepancy |
|---|---:|---:|---:|
| Settled sales | 1,000,000 | 1,000,000 | 0 |
| Settled refunds | 100,000 | 80,000 | −20,000 |
| Settled fees | 20,000 | 40,000 | +20,000 |
| **Net collected** | **880,000** | **880,000** | **0** |

Both yield `net_collected = 880,000`, yet:

- Refunds in the report are understated by **20,000**.
- Fees in the report are overstated by **20,000**.
- Two offsetting errors make the final KPI **coincidentally match**, without proving component accuracy.

When a total discrepancy occurs, drill down from **KPI → components → source/date/currency groups → transaction keys**. Even when the KPI matches, verify key components and guardrails per policy.

### 10.2. SQL Example Aggregating Components and KPI

Assume two normalized tables:

~~~text
ledger_business_events(
    source_system, business_date, event_id,
    currency, event_type, status, amount_minor
)

mart_business_events(
    source_system, business_date, event_id,
    currency, event_type, status, amount_minor
)
~~~

Pre-verified constraints: one row per event ID on each side; `amount_minor` **non-NULL**, **non-negative**, in a defined minor unit; `event_type` in `SALE`, `REFUND`, `FEE`; `status` within an allowed domain. The example considers only **`SETTLED` events**; non-qualifying events must be tracked separately.

~~~sql
WITH facts AS (
    SELECT
        'SOURCE' AS side, source_system, business_date,
        currency, event_type, status, amount_minor
    FROM ledger_business_events
    WHERE business_date = DATE '2026-12-09'

    UNION ALL

    SELECT
        'TARGET' AS side, source_system, business_date,
        currency, event_type, status, amount_minor
    FROM mart_business_events
    WHERE business_date = DATE '2026-12-09'
),
components AS (
    SELECT
        side, source_system, business_date, currency,
        COUNT(*) FILTER (
            WHERE status = 'SETTLED' AND event_type = 'SALE'
        ) AS settled_sale_events,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'SALE'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS sales_minor,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'REFUND'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS refunds_minor,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'FEE'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS fees_minor
    FROM facts
    GROUP BY side, source_system, business_date, currency
)
SELECT
    side, source_system, business_date, currency,
    settled_sale_events,
    sales_minor,
    refunds_minor,
    fees_minor,
    sales_minor - refunds_minor - fees_minor AS net_collected_minor
FROM components
ORDER BY source_system, currency, side;
~~~

**This comparison is not complete merely because both SOURCE and TARGET rows are printed.** The next step is joining the two sides by `source_system, business_date, currency`, computing **component-level deltas**, counting missing/unexpected `event_id`s, and inspecting events outside contract statuses or types. Never look solely at `net_collected_minor` and ignore refunds/fees.

### 10.3. Commonly Misunderstood KPIs

| KPI | Mandatory Semantic Question |
|---|---|
| **Order count** | Created orders, paid orders, delivered orders, or non-cancelled orders? |
| **Transaction count** | Counting payments, settlements, events, or retry attempts? |
| **Unit volume** | Line item rows, `SUM(quantity)`, or orders containing the product? |
| **Revenue** | Gross/net, before/after tax, fees, discounts, refunds? |
| **AOV** | Revenue / valid orders or total created orders? |
| **Conversion rate** | Is numerator/denominator session, user, lead, or order? Deduplicated? |
| **Refund rate** | Refunds attributed by refund date or original order date? |

Two teams using the same prose formula over different **eligible populations** will produce different numbers without any pipeline bug. Standardize the metric contract before labeling a discrepancy `KPI_MISMATCH`.

## 11. Discrepancy Thresholds: When Is a Delta Acceptable?

A system should not apply one universal threshold across all data.

### 11.1. Exact-Match Reconciliation

For a finalized VND ledger, the rule may be:

\[
\Delta = \text{TargetTotal} - \text{SourceTotal},
\qquad
\text{PASS if }\Delta = 0
\]

For critical individual settlement IDs, require **zero missing/extra/duplicate keys and identical amount/currency**, even when the period totals match.

### 11.2. Reconciliation with Approved Tolerance

Some estimated or foreign-currency datasets may use owner-approved absolute and relative thresholds:

\[
|\Delta|
\le
\max\!\left(
\epsilon_{\mathrm{abs}},
\epsilon_{\mathrm{rel}}\times |\text{SourceTotal}|
\right).
\]

Here \(\epsilon_{\mathrm{abs}}\) has **a specific currency unit**; \(\epsilon_{\mathrm{rel}}\) is unitless. When source equals 0, the relative term is 0 and only the absolute threshold applies. This is an **illustrative policy formula**; some systems require both conditions simultaneously or zero tolerance.

For example, an estimated report has:

- Source total **10,000,000 VND**.
- Discrepancy **8,000 VND**.
- Absolute threshold **5,000 VND**.
- Relative threshold **0.1%**.

The relative limit is 10,000 VND, so the combined threshold is **10,000 VND**, and the 8,000 VND discrepancy is **within tolerance**.

**Within tolerance does not mean absolutely exact.** Log the discrepancy, acceptance rationale, policy, and exception history, while enforcing hard gates on critical amounts/IDs.

### 11.3. Error Budgets and Reconciliation SLOs

A data product may define:

- **Key reconciliation SLI:** `matched_expected_settlements / expected_settlements`.
- **SLO:** at least 99.99% of source keys match exactly over a 30-day window.
- **Guardrail:** 0 posted settlements in mandatory scopes published with unverified currency or payout account.
- **Absolute delta magnitude:** track \(\sum |\Delta_i|\), not merely \(|\sum \Delta_i|\).

If some keys remain unverified because the authoritative source is incomplete, report **UNKNOWN / NOT_READY** — never drop them from the denominator to inflate rates, and never mark them PASS.

### 11.4. Grouping to Detect Anomalies

Beyond overall period totals, monitor:

- By **event-time day/window** and **reporting cutoff**.
- By **source_system, merchant_id, transaction type, currency**.
- By **amount tier** or high-value entities.
- By **processing state**, batch, schema version, and rule version.
- By **error age**, unresolved key count, and revised report versions.

Anomaly detection can alert on spikes in mismatch counts or total delta. However, **an anomaly detector is only a signal**, not a replacement for explainable reconciliation rules and an authoritative source.

## 12. Java 17: Key-Level Reconciliation with Integer Monetary Units

Java can aggregate two snapshots for a period and reconcile key by key. Use **`BigInteger` for amounts in minor units** to avoid floating-point errors and overflow when summing many `long` values. If inputs store decimal money, use `BigDecimal` with explicit scale and rounding rules.

~~~java
import java.math.BigInteger;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SettlementReconciler {
    enum Result {
        MATCH,
        MISSING_IN_TARGET,
        UNEXPECTED_IN_TARGET,
        AMOUNT_MISMATCH,
        CURRENCY_MISMATCH
    }

    record Key(
            String sourceSystem, LocalDate settlementDate,
            String settlementId
    ) {
        Key {
            if (sourceSystem == null || sourceSystem.isBlank()
                    || settlementId == null || settlementId.isBlank()) {
                throw new IllegalArgumentException("Missing business key");
            }
            Objects.requireNonNull(settlementDate, "settlementDate");
        }
    }

    record Row(Key key, String currency, BigInteger amountMinor) {
        Row {
            Objects.requireNonNull(key, "key");
            if (currency == null || currency.isBlank()) {
                throw new IllegalArgumentException("Missing currency");
            }
            Objects.requireNonNull(amountMinor, "amountMinor");
        }
    }

    record Report(
            Map<Result, Long> counts,
            Map<String, BigInteger> targetMinusSourceByCurrency,
            List<String> exceptions
    ) {}

    static Map<Key, Row> indexUnique(List<Row> rows) {
        Map<Key, Row> indexed = new HashMap<>();
        for (Row row : rows) {
            if (indexed.putIfAbsent(row.key(), row) != null) {
                throw new IllegalArgumentException(
                        "Duplicate settlement key: " + row.key());
            }
        }
        return indexed;
    }

    static Map<String, BigInteger> totalsByCurrency(List<Row> rows) {
        Map<String, BigInteger> totals = new HashMap<>();
        for (Row row : rows) {
            totals.merge(
                    row.currency(), row.amountMinor(), BigInteger::add);
        }
        return totals;
    }

    static Report reconcile(List<Row> source, List<Row> target) {
        Map<Key, Row> src = indexUnique(source);
        Map<Key, Row> dst = indexUnique(target);

        Set<Key> keys = new HashSet<>(src.keySet());
        keys.addAll(dst.keySet());

        Map<Result, Long> counts = new EnumMap<>(Result.class);
        for (Result kind : Result.values()) {
            counts.put(kind, 0L);
        }
        List<String> exceptions = new ArrayList<>();

        for (Key key : keys) {
            Row s = src.get(key);
            Row d = dst.get(key);
            Result kind;

            if (s == null) {
                kind = Result.UNEXPECTED_IN_TARGET;
            } else if (d == null) {
                kind = Result.MISSING_IN_TARGET;
            } else if (!s.currency().equals(d.currency())) {
                kind = Result.CURRENCY_MISMATCH;
            } else if (!s.amountMinor().equals(d.amountMinor())) {
                kind = Result.AMOUNT_MISMATCH;
            } else {
                kind = Result.MATCH;
            }

            counts.put(kind, counts.get(kind) + 1);
            if (kind != Result.MATCH) {
                exceptions.add(key + " => " + kind);
            }
        }

        // Never combine monetary amounts from distinct currencies.
        Map<String, BigInteger> delta =
                new HashMap<>(totalsByCurrency(target));
        totalsByCurrency(source).forEach(
                (currency, amount) ->
                    delta.merge(currency, amount.negate(), BigInteger::add)
        );

        return new Report(
                Map.copyOf(counts),
                Map.copyOf(delta),
                List.copyOf(exceptions));
    }

    static Row row(String id, long amount) {
        return new Row(
                new Key("GATEWAY_A", LocalDate.of(2026, 12, 9), id),
                "VND", BigInteger.valueOf(amount));
    }

    public static void main(String[] args) {
        List<Row> source = List.of(
                row("P001", 100000),
                row("P002", 200000),
                row("P003",  50000),
                row("P004",  40000));

        List<Row> target = List.of(
                row("P001", 100000),
                row("P002", 180000),
                row("P004",  40000),
                row("P005",  30000));

        Report report = reconcile(source, target);
        System.out.println(report.counts());
        System.out.println(report.targetMinusSourceByCurrency());
        report.exceptions().forEach(System.out::println);
    }
}
~~~

Expected output, independent of `Map` print order:

~~~text
MATCH = 2
AMOUNT_MISMATCH = 1
MISSING_IN_TARGET = 1
UNEXPECTED_IN_TARGET = 1
CURRENCY_MISMATCH = 0
targetMinusSourceByCurrency = {VND=-40000}
~~~

**Preconditions and limitations of the program:**

- Inputs must be **two finalized snapshots or aligned by cutoff/version**. Java does not verify on its own that the source is the source of truth.
- `indexUnique` rejects duplicate keys instead of silently dropping copies. That is the right behavior for a **one settlement per key** contract.
- The program sums amounts **separately per currency**. Totals by currency can be reconciled at the aggregate level, yet **differing currencies on the same key remain an error**.
- `Row` omits status because the example assumes data already passed `POSTED` filtering/checks; real environments need status fields and applicability policies.
- To get total absolute delta \(\sum|\Delta_i|\), extend the loop to sum absolute differences only across cases with **compatible currency units**; never combine USD and VND into one figure.
- A target record whose amount matches the source may still be inaccurate on merchant, accounting date, or status. Add appropriate rules per `rule_id`.
- Reconciling large datasets in Java requires I/O optimization, partitioning, and avoiding loading full datasets into RAM; SQL/stream processing with state and checkpoints may fit better.

## 13. Scenarios That Easily Produce Wrong Conclusions

### 13.1. Equal COUNTs Yet Different Data

If the source has IDs `A,B,C,D` and the target has `A,B,D,E`, both have 4 IDs yet `C` is missing and `E` is unexpected. Use **key-based full join / anti-join**, not counts alone.

### 13.2. Equal SUMs Yet Offsetting Errors

Two erroneous transactions of **+20,000** and **−20,000** yield a net total delta of 0. Measure **key-level mismatches** and the sum of absolute deltas.

### 13.3. A Payment Instruction Resubmitted

Retries or replays can create two rows with the same `payment_id` or `settlement_id`. Raw counts and sums inflate counts/totals even though the business had **one logical transaction**. Define an idempotency key and deduplicate only per evidence-backed policy, never using `SELECT DISTINCT *` to mask duplicate errors across rows with differing metadata.

### 13.4. Target Differs Due to Late-Arriving Events

The source closed Dec 9, while the target received late events at 00:15 on Dec 10. Comparing against a 00:00 snapshot may show missing records simply because the pipeline had **not converged yet**, not permanent loss. Still, if the SLA requires completion before 00:05, it remains a **timeliness** breach. Store:

- `as_of` and source/target snapshots.
- `source_watermark`, `target_watermark`.
- Late-arrival acceptance window.
- Publication time and `PROVISIONAL / FINAL / CORRECTED` status.

### 13.5. Backfill Causes Double Counting

Backfills can re-insert settlements into aggregate tables if the pipeline is not idempotent. When discrepancies arise, inspect **load history, idempotency keys, partitions, and UPDATE/INSERT logic**. Never insert duplicate rows merely to raise coverage.

### 13.6. Checking Only Matched Keys

A query starting with `INNER JOIN` and dividing `matched / joined` can report 100%, even if 10,000 source IDs never reached the target and were excluded from the join. The **source denominator** must include missing keys; report unmatched record counts as well.

### 13.7. Same Currency, Wrong Scale

The source stores `10000` cents = **100 USD**, while the target interprets `10000` as **10,000 USD**. Both fields are integers and currency is USD, yet **unit/scale** is wrong. To check accuracy, the contract must specify **currency unit and scale**, not just the `currency` column.

### 13.8. Both Sides Match Yet Share the Same Upstream Bug

Both source and target pull a faulty amount from the same API. They will match 100%. Critical controls need an **independent source** (e.g., verified transaction documents, bank statements, or physical confirmations) and separate verification processes.

## 14. Quality Monitoring and Discrepancy Handling in the Pipeline

### 14.1. Minimum Metric Suite

| Metric | Meaning | Recommended Breakdowns |
|---|---|---|
| `expected_key_count` | Expected logical keys from authoritative source | Date, source, merchant, currency |
| `matched_key_count` | Keys present on both sides with required fields matching | Business segment |
| `missing_key_count` | Source keys absent in target | Source, date, backlog age |
| `unexpected_key_count` | Target keys outside authoritative scope | Source, batch, cause |
| `duplicate_key_count` | Keys with more than one row on either side | Source/target, partition |
| `amount_mismatch_count` | Keys with mismatched amounts | Currency, merchant, value tier |
| `signed_amount_delta` | Signed total target − source | **Per currency**, status |
| `absolute_delta_sum` | Sum of absolute deltas across comparable keys | Per currency, severity |
| `unverifiable_count` | Keys lacking authoritative source/currency/value to conclude | Reason code, owner |
| `kpi_component_delta` | Discrepancies in sales/refunds/fees | KPI definition and version |
| `reconciliation_latency` | Time from source close to final reconciliation | SLA, watermark, batch |

Every metric needs a **denominator**, grain, timestamp, version, and evaluation status to prevent artificially pretty rates.

### 14.2. Traceable Exception Record Template

~~~text
reconciliation_run_id
source_snapshot_id, target_snapshot_id
business_date, source_system, settlement_id
currency, source_amount_minor, target_amount_minor
difference_minor
exception_type, reason_code, severity
source_record_ref, target_record_ref
rule_version, metric_version, observed_at
owner, action, resolution_status
resolved_at, correction_run_id
~~~

Avoid storing account numbers, customer names, or sensitive transaction details in general logs; use trace keys and access-controlled evidence references.

### 14.3. Risk-Based Response Workflow

1. **Verify the incident is real:** confirm snapshots, authoritative source, currency, status, period, and cutoff.
2. **Rule out measurement bugs:** ensure the query has no fan-out joins, does not drop NULLs, and does not alter units or grain.
3. **Scope the impact:** group by source, merchant, currency, partition, hour, and pipeline version.
4. **Estimate impact:** affected IDs, total delta per currency, published metrics, and downstream business actions exposed.
5. **Apply containment:** alert, flag `PROVISIONAL`, hold financial reports, quarantine records, or block payouts per policy.
6. **Fix at the right source:** fix mappers, monetary sources, join keys, statuses, replays, or backfills using idempotency.
7. **Re-measure:** re-run reconciliation over affected scope, checking that duplicates do not rise and no data is dropped elsewhere.
8. **Maintain audit trail:** retain before/after results, approvers, formula changes, republication timestamps, and consumer notifications.

A discrepancy in total money may require immediate action even at a tiny error rate. Conversely, a minor discrepancy in a non-critical display field can be tracked under a different policy. Never let aggregate metrics mask **high-risk transactions**.

## 15. Practice Exercises with Solutions

### Scenario A — Totals, Counts, and Discrepancy Breakdown

Verified source and target table contain:

| ID | Source (VND) | Target (VND) |
|---|---:|---:|
| P001 | 100,000 | 100,000 |
| P002 | 200,000 | 180,000 |
| P003 | 50,000 | — |
| P004 | 40,000 | 40,000 |
| P005 | — | 30,000 |

**Questions:**

1. Count source and target IDs. Would comparing counts detect any error?
2. Compute source total, target total, and signed delta `target − source`.
3. Classify each key as `MATCH`, `MISSING`, `UNEXPECTED`, or `AMOUNT_MISMATCH`.
4. Compute the sum of absolute key-level deltas.
5. If only an alert `ABS(SUM(target) - SUM(source)) > 50000` existed, would the system catch the problem?
6. Can 40,000 VND already be called an actual financial loss?

**Suggested Solutions:**

1. Both have **4 IDs**; count comparison **misses** missing P003 and unexpected P005.
2. Source **390,000**, target **350,000**, delta **−40,000 VND**.
3. MATCH: P001, P004; AMOUNT_MISMATCH: P002; MISSING_IN_TARGET: P003; UNEXPECTED_IN_TARGET: P005.
4. \(|−20,000|+|−50,000|+|+30,000|=\mathbf{100,000}\) VND.
5. **No**, because \(|−40,000| < 50,000\) under that illustrative threshold. Metrics `mismatch_count`, `missing_count`, and `absolute_delta_sum` must still alert per policy.
6. **Not yet.** This is a data discrepancy; actual financial loss requires verifying documents, real impact, and settlement status.

### Scenario B — Net Revenue Matches Yet Components Are Wrong

Both systems report `net_collected = 880,000 VND`:

~~~text
SOURCE:
  settled_sales   = 1,000,000
  settled_refunds =   100,000
  settled_fees    =    20,000

TARGET:
  settled_sales   = 1,000,000
  settled_refunds =    80,000
  settled_fees    =    40,000
~~~

**Questions:**

1. Explain why both net figures equal 880,000.
2. Which components differ and what is the sum of absolute component deltas?
3. Can you conclude accuracy of the KPI and all underlying documents is PASS?
4. If both sides attribute refunds using **different dates**, should you immediately treat it as an ETL bug?

**Answers:**

1. Source: \(1,000,000-100,000-20,000=880,000\). Target: \(1,000,000-80,000-40,000=880,000\). Two discrepancies offset.
2. Refunds differ by **−20,000**; fees differ by **+20,000**; total absolute component discrepancy is **40,000 VND**.
3. **No.** Reconcile refunds, fees, and individual transaction keys; a coincidentally matching net number does not prove component accuracy.
4. **Not yet.** First align the metric contract, business date, cutoff window, and refund attribution rule. If definitions differ, it may be a **semantic mismatch** rather than a data pipeline bug.

### Scenario C — Join Fan-Out and Business Quantities

Given two payments:

~~~text
P1: amount_vnd = 100000, 3 order_items
P2: amount_vnd = 200000, 2 order_items
~~~

A query joins payments with items and computes `SUM(payment.amount_vnd)`.

**Questions:**

1. What amount can the joined query return?
2. What is the true total payment amount?
3. Is `SUM(DISTINCT payment.amount_vnd)` the right fix in all cases?
4. If the goal is total **units sold**, should you use `COUNT(*)` on payments, item row count, or `SUM(quantity)`?

**Answers:**

1. \(3\times100,000+2\times200,000=\mathbf{700,000}\) VND, because payments were multiplied by item counts.
2. \(100,000+200,000=\mathbf{300,000}\) VND.
3. **No.** Two valid payments can share the same amount; `SUM(DISTINCT amount)` drops one payment's money.
4. Base it on grain. If each item row has a `quantity` column representing units, use **`SUM(quantity)` after filtering appropriate statuses**, not payment count.

### Scenario D — Late-Arrival Window and Report Status

The authoritative source finalized 10,000 settlement IDs for Dec 9. At 00:30 on Dec 10, the target table has 9,990 IDs. By 01:15, the remaining 10 IDs appear; 6 of them missed the 15-minute ingest SLA.

**Questions:**

1. What is coverage at 00:30 and at 01:15?
2. Does 100% coverage at 01:15 prove 100% timeliness?
3. How should the daily report issued at 00:30 be handled once the 10 late IDs arrive?
4. If the authoritative source is not yet confirmed finalized, can you officially conclude exactly 10 IDs are missing?

**Answers:**

1. `9,990/10,000 = 99.9%` at 00:30; `10,000/10,000 = 100%` at 01:15.
2. **No**. IDs arriving past SLA remain late, even when present in a later snapshot.
3. Record version/cutoff, recompute totals, assess impact, and publish a **CORRECTED** edition if required by the reporting contract; never overwrite history without audit.
4. **No**; before the manifest is final, expected counts can change, so the status should remain provisional/unknown.

## 16. Checklist Before Publishing Reconciliation Results

- [ ] Identified **authoritative source**, verification method, and owner.
- [ ] Both sides use the **same grain, business keys, period, status, and snapshot/cutoff**.
- [ ] Denominator derives from the **expected set**, not only matched records.
- [ ] Checked **NULLs, duplicate keys, invalid statuses, currency, unit, and scale** before comparing amounts.
- [ ] Reconciled **missing/unexpected keys**, not just `COUNT(*)`.
- [ ] Reconciled **logical counts**, totals by currency, signed delta sum, and absolute delta sum.
- [ ] Verified joins **do not multiply grain**, avoiding `SUM(DISTINCT amount)` to patch fan-out.
- [ ] KPIs have a **metric contract**, formula, components, status conditions, dates, and refund/fee rules.
- [ ] Defined **tolerance, hard gates, SLI/SLO** policies, and approved exceptions.
- [ ] When sources or reconciliation schedules are unready, emit **UNKNOWN / NOT_READY**, never PASS.
- [ ] Implemented workflows for **late arrival, replay, backfill, idempotency, and correction versions**.
- [ ] Can trace **affected IDs, discrepancy amounts, causes, and evidence**.
- [ ] Sliced results by **source, date, merchant, currency, and high-risk entities**.
- [ ] On discrepancies, assess business impact before concluding **actual financial loss**.

## Key Takeaways

- **Accuracy does not equal validity**: a properly typed value can diverge from reality, and two identically wrong copies can reconcile cleanly.
- **Key-level reconciliation** detects missing, extra, and mismatched transactions; **aggregate reconciliation** spots net discrepancies quickly; **KPI reconciliation** validates business formulas and semantics. All three tiers reinforce rather than replace one another.
- **Totals and counts can match while data remains wrong**, due to offsetting errors, missing/extra keys, or join fan-out.
- Money must be compared by **currency, unit, scale, sign, effective time, and rounding policy**; use `NUMERIC`/`BigDecimal` or integer minor units instead of `float/double`.
- SQL/Java detect discrepancies, yet reliable data control also requires **authoritative sources, snapshots, lineage, error handling, post-fix reconciliation, and monitoring across all other quality dimensions**.

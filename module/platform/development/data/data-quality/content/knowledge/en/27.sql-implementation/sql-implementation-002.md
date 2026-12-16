# Measuring Pass Rates with Conditional Expressions and Aggregation

## Lesson Objectives

In the **DATA_QUALITY** module, checking whether a column has the “right data type” is not enough to know whether the data is **complete, valid, accurate, consistent, unique, and timely**. Once a quality rule is defined, the core job of SQL is to: **count the eligible subjects accurately**, **classify them into PASS/FAIL/UNKNOWN/NOT_APPLICABLE**, and then aggregate them into **counts, rates, quality gates, and auditable evidence**. A seemingly simple division can go wrong if `NULL` values are missed, rows are multiplied after a `JOIN`, or the wrong denominator is chosen.

This lesson belongs to the **SQL Implementation** chapter, covering the topic **“Measuring Pass Rates with Conditional Expressions and Aggregation”**. It uses **PostgreSQL 14+** to practice `CASE`, `COUNT`, `SUM`, `AVG`, `FILTER`, `COUNT(DISTINCT)`, `NULLIF`, `GROUP BY`, `GROUPING SETS`, and **window functions** on a single shared dataset. Afterward, we cross-check the results with a framework-free **Java 17** program and design how to feed metrics into a pipeline quality gate.

After completing this lesson, you will be able to:

1. Properly define **population**, **eligible**, **PASS**, **FAIL**, **UNKNOWN**, **NOT_APPLICABLE**, and unevaluated records.
2. Explain SQL **three-valued logic** (TRUE, FALSE, UNKNOWN from `NULL`) and avoid turning UNKNOWN into PASS.
3. Compare conditional aggregate styles using `CASE WHEN`, `COUNT(*) FILTER (WHERE...)`, and `AVG`, and understand the limits of each.
4. Calculate **pass rates** with a valid denominator, handle **zero denominators**, and control integer division.
5. Simultaneously compute **per-rule pass rates**, **the rate of records with at least one failure**, **source completeness**, and rates by tenant/window.
6. Detect errors caused by **JOIN fanout**, duplicate business keys, missing source rows, retries, and policy version changes.
7. Produce reports containing **rule ID/version, grain, evidence as-of, manifest, owner, threshold, and decision status**.
8. Use SQL to check all six quality dimensions with rules that have different applicability conditions.
9. Independently verify the dataset of **24 events × 7 rules = 168 verdicts** using Java 17 and assertions.
10. Design a quality gate that does not automatically publish data when evidence is missing or a hard rule has already failed.

**Limitations:** The figures, customer IDs, timestamps, thresholds, and reconciliation sources in this lesson are **illustrative fixtures**, not real data or universal policies. The SQL examples can run within a single PostgreSQL session; this does not claim execution on a production system. SQL is a measurement tool; **correct business semantics** require a contract and an authoritative verification source.

---

## 1. Start with the Rate Definition, Not the SQL Statement

### 1.1. A Pass Rate Is Meaningful Only When the Unit and Denominator Are Defined

Suppose you want to measure the rule **“settled orders must have a customer ID”**. First, you must answer:

- **Grain:** one logical order event, or one raw row received from a message broker?
- **Scope:** tenants A/B, two windows W1/W2, only `SETTLED` orders or all statuses?
- **Eligible:** orders that are genuinely **required** to have a `customer_id`.
- **FAIL:** `customer_id` is `NULL` or blank after approved normalization.
- **PASS:** eligible and ID is present, which does not automatically mean reference/accuracy checks are valid.
- **UNKNOWN:** cannot yet be verified due to missing snapshot/rule evidence.
- **NOT_APPLICABLE:** canceled orders that the contract allows to omit `customer_id`.
- **Denominator:** the count of **logical eligible events** per a confirmed source, not automatically `COUNT(*)` of an arbitrary table.
- **As-of:** source window/rule/reference versions at assessment time.
- **Action:** warning, quarantine, or hard block per the business contract.

If every eligible unit is evaluated and there are no UNKNOWNs:

\[
\text{Pass rate}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}\times100\%.
\]

If UNKNOWN exists, you must **separate the statuses**. A rate over **classified** units is:

\[
\text{Observed pass rate}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}\times100\%
\]

but it **cannot** be called a certified pass rate over the entire eligible set. The verified PASS share over all eligible units is:

\[
\text{Verified PASS share}
=\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}+N_{\mathrm{UNKNOWN}}}\times100\%.
\]

This is the **verified PASS share**, **not** an estimate of true quality when UNKNOWN is high. A gate can be designed to return `HOLD_EVIDENCE` if UNKNOWN exists in a critical scope instead of reporting a misleading percentage.

### 1.2. Four Counts That Cannot Be Merged Arbitrarily

| Status | Meaning | Included in eligible? | Included in pass numerator? |
| --- | --- | --- | --- |
| **PASS** | Checked and satisfies the rule | Yes | Yes |
| **FAIL** | Checked and violates the rule | Yes | No |
| **UNKNOWN** | In scope, but lacks evidence to conclude | Yes | No |
| **NOT_APPLICABLE** | Outside the rule's scope | No | No |

There is also the **NOT_EVALUATED** state: a result should have been produced for a rule/window, but the job did not run or generated no evaluation record. It is **not** NOT_APPLICABLE. When an entire event or partition is missing, you cannot spot it by looking only at the verdict table; you need an **independent source manifest and rule execution coverage**.

**A PASS on one rule does not prove a record is “good” across all dimensions.** An order with a present `customer_id` may still reference a nonexistent ID, have a negative amount, or arrive late.

### 1.3. Distinguishing Three Common Rates

| Rate | Numerator / denominator | Question answered |
| --- | --- | --- |
| **Rule pass rate** | Eligible units that PASS a rule / eligible units for that rule | How well does this rule perform? |
| **Record all-rules-pass rate** | Business records with no FAIL/UNKNOWN across **all applicable required rules** / records in publication scope | How many records are clean enough per the committed check suite? |
| **Source completeness rate** | Unique expected IDs received and processed properly / expected IDs in the authoritative manifest | Did the source deliver all expected subjects? |

The denominators of these three rates **may differ**. Never average seven rule pass rates and claim “this percentage of orders are clean,” because a single order can fail multiple rules and reference rules have different applicability conditions.

---

## 2. SQL with NULL and Three-Valued Logic

### 2.1. `NULL` Equals Neither TRUE Nor FALSE

In PostgreSQL:

~~~sql
SELECT
    (NULL::text = 'C001') AS equal_test,
    (NULL::text <> 'C001') AS not_equal_test,
    (NULL::text IN ('C001','C002')) AS in_test,
    (NULL::text IS NULL) AS is_null_test,
    (NULL::text IS DISTINCT FROM 'C001') AS null_safe_diff;
~~~

The first three expressions return **NULL/UNKNOWN**. `IS NULL` returns TRUE, and `IS DISTINCT FROM` has **NULL-safe** semantics.

Common mistakes:

~~~sql
-- Does not catch NULL as expected:
WHERE customer_id <> 'C001';

-- Does not catch NULL values with IN/NOT IN:
WHERE customer_id NOT IN ('C001','C002');

-- Not sufficient to check for missing IDs:
WHERE customer_id = '';
~~~

The right way to check when the contract treats `NULL` or whitespace-only strings as missing:

~~~sql
WHERE customer_id IS NULL
   OR BTRIM(customer_id)='';
~~~

**A consistent normalization policy is required.** By default, `BTRIM` in PostgreSQL handles standard spaces and does not automatically match every Unicode whitespace rule. If data contains non-breaking spaces, zero-width characters, multilingual normalization, or case-sensitive identifiers, the rule must specify the exact transformation and keep SQL and Java aligned.

### 2.2. Traps of `COUNT(expr)` and `COUNT(boolean_expression)`

~~~sql
WITH examples AS (
    SELECT 1 AS id,TRUE AS passed
    UNION ALL
    SELECT 2,FALSE
    UNION ALL
    SELECT 3,NULL::boolean
)
SELECT
    COUNT(*) AS all_rows,
    COUNT(passed) AS nonnull_values,
    COUNT(passed = TRUE) AS nonnull_boolean_comparisons,
    COUNT(*) FILTER (WHERE passed IS TRUE) AS true_rows,
    COUNT(*) FILTER (WHERE passed IS FALSE) AS false_rows,
    COUNT(*) FILTER (WHERE passed IS NULL) AS unknown_rows
FROM examples;
~~~

Results:

| all_rows | nonnull_values | nonnull_boolean_comparisons | true_rows | false_rows | unknown_rows |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **3** | **2** | **2** | **1** | **1** | **1** |

**Reason:** `COUNT(expr)` counts every **non-NULL** value; FALSE is counted too. Therefore, `COUNT(passed)` or `COUNT(amount > 0)` is **not** the PASS count if the expression can evaluate to FALSE.

### 2.3. `CASE` Without `ELSE` Produces NULL Implicitly

~~~sql
WITH examples AS (
    SELECT 1 AS id,'PASS'::text AS verdict
    UNION ALL SELECT 2,'FAIL'
    UNION ALL SELECT 3,'UNKNOWN'
    UNION ALL SELECT 4,'NOT_APPLICABLE'
)
SELECT
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS passes_sum_case,
    COUNT(CASE WHEN verdict='PASS' THEN 1 END)
        AS passes_count_case,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS passes_filter,
    AVG(CASE
        WHEN verdict='PASS' THEN 1.0
        WHEN verdict='FAIL' THEN 0.0
        ELSE NULL
    END) AS observed_pass_fraction
FROM examples;
~~~

All three PASS counts return **1**; `observed_pass_fraction=0.5` because `AVG` ignores UNKNOWN and NOT_APPLICABLE. You **must not** call `0.5` the pass rate of the original four records or of an entire eligible set that contains UNKNOWN.

A dangerous accidental choice:

~~~sql
AVG(CASE WHEN verdict='PASS' THEN 1.0 ELSE 0.0 END)
~~~

This expression maps both UNKNOWN and NOT_APPLICABLE to `0`, which **changes the semantics of the rule**. Conversely, using `WHEN verdict='FAIL' THEN 0 ELSE 1` turns UNKNOWN/N/A into PASS. Both approaches are wrong unless explicitly defined by the contract.

### 2.4. Comparing Four Conditional Aggregate Approaches

| Approach | Example | Key point to remember |
| --- | --- | --- |
| **FILTER** | `COUNT(*) FILTER (WHERE verdict='PASS')` | Clear in PostgreSQL; does not implicitly multiply NULLs. |
| **SUM CASE** | `SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)` | Portable across many SQL dialects; on an empty set, `SUM` can return NULL. |
| **COUNT CASE** | `COUNT(CASE WHEN verdict='PASS' THEN 1 END)` | Counts only branches returning non-NULL; implicit `ELSE NULL`. |
| **AVG CASE** | `AVG(CASE WHEN verdict='PASS' THEN 1.0 WHEN verdict='FAIL' THEN 0.0 END)` | Computes percentage over verified verdicts only, **dropping UNKNOWN/N/A**. |

`FILTER` is convenient PostgreSQL syntax; some other SQL engines only support `SUM(CASE...)`. When porting across dialects, check differences in booleans, integer division, `BTRIM`, timestamps, and aggregate functions.

---

## 3. End-to-End Dataset: 24 Orders, 2 Windows, 2 Tenants

### 3.1. Grain and Assumed Data Sources

Each row is **one logical event** with a unique `event_id`. Two windows:

- **W1:** 2026-12-09, `event_time` 09:00 in UTC+07.
- **W2:** 2026-12-10, `event_time` 09:00 in UTC+07.

Two tenants **A/B**, each with **6 logical events per window**. All **24** events are evenly split:

| Window | Tenant | n in fixture | Source expected | SETTLED eligible |
| --- | --- | --- | ---: | ---: |
| W1 | A | 1–6 | **6** | **5** |
| W1 | B | 7–12 | **6** | **6** |
| W2 | A | 13–18 | **6** | **5** |
| W2 | B | 19–24 | **6** | **6** |
| **Total** | | 1–24 | **24** | **22** |

Two events, `E006` and `E018`, have `order_status=CANCELLED`. Under this illustrative contract, **the seven business rules below apply only to SETTLED orders**. Therefore, all of their verdicts on E006/E018 are NOT_APPLICABLE. In production, canceled records can still be subject to other controls (identity/audit/timeliness); do not assume they are “exempt from quality checks” in all cases.

### 3.2. Seven Rules Across Six Quality Dimensions

| Rule ID | Dimension | Applicability condition | When does it FAIL? | Hard block? |
| --- | --- | --- | --- | --- |
| `R_CUSTOMER_REQUIRED` | Completeness | SETTLED | `customer_id` is NULL/blank | No |
| `R_AMOUNT_POSITIVE` | Validity | SETTLED | `amount` is NULL or ≤0 | **Yes** |
| `R_CURRENCY_ALLOWED` | Validity | SETTLED | `currency` is NULL or not in VND/USD | No |
| `R_LEDGER_MATCH` | Accuracy | SETTLED, ledger authority final | `amount` differs from `ledger_amount` | **Yes** |
| `R_CUSTOMER_REFERENCE` | Consistency | SETTLED and `customer_id` present | ID does not exist / is inactive in master for same tenant and business time | No |
| `R_ORDER_KEY_UNIQUE` | Uniqueness | SETTLED | `business_order_key` duplicated within same tenant/window | No |
| `R_RECEIVED_WITHIN_SLA` | Timeliness | SETTLED, timestamps complete | `received_at` more than **10 minutes** after `event_time` | No |

The amount and accuracy CDEs are treated as **P0 hard controls in the fixture**. That is purely an **illustrative policy** to explain publication gates, and does not mean every real-world order system must share the same rule. When ledger evidence is not yet final, `R_LEDGER_MATCH` must return **UNKNOWN**, rather than automatically treating missing authority as FAIL or PASS.

### 3.3. Intentionally Planted Defects

| Event IDs | Violation |
| --- | --- |
| `E002`, `E015`, `E021` | Missing customer ID. |
| `E004`, `E012`, `E016`, `E024` | Amount ≤0; also differs from verified ledger. |
| `E007`, `E017` | Amount >0 but differs from ledger. |
| `E005`, `E011`, `E019` | Invalid currency; E011 is NULL. |
| `E010`, `E014` | Customer ID does not exist in tenant's reference master. |
| `E008`/`E009`, `E022`/`E023` | Two pairs with duplicate `business_order_key` in the relevant namespace. |
| `E003`, `E020`, `E023` | Received past the 10-minute SLA. |

**Do not miscount:** Each of the four non-positive amount events has **two rule failures** (validity + accuracy), and E023 has **two failures** (uniqueness + timeliness). Consequently, total **finding occurrences** exceed **unique affected events**.

### 3.4. Expected Results for Self-Verification

| Metric | Result |
| --- | ---: |
| Source logical events | **24** |
| SETTLED events | **22** |
| Canceled / outside scope of the 7 rules | **2** |
| Rules per event | **7** |
| Total verdict rows | **24 × 7 = 168** |
| Eligible verdicts across all seven rules | **151** |
| NOT_APPLICABLE verdicts | **17** |
| UNKNOWN verdicts | **0** |
| PASS verdicts | **126** |
| FAIL verdicts | **25** |
| Unique SETTLED events with ≥1 FAIL | **20** |
| SETTLED events passing all rules | **2** |

For rule observations over eligible units:

\[
\text{Overall rule-observation pass share}
=\frac{126}{151}\times100\%\approx83.44\%.
\]

However, only **2/22 ≈ 9.09%** of SETTLED events pass **all** rules (in the fixture with complete evidence). These are two different metrics. The 83.44% figure is an aggregate of **rule evaluations**, **not** the percentage of clean orders; if used, it must be clearly named and have its denominator stated.

---

## 4. PostgreSQL: Preparing Source Tables and the Manifest

All tables and views in the examples below are **TEMP**. Run them from start to finish in **a single PostgreSQL 14+ session**; do not copy them to production and create identically named tables without verifying the schema, role, and real data.

### 4.1. Independent Source Manifest Table

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    source_snapshot_id text NOT NULL,
    finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    PRIMARY KEY (window_id,tenant_id)
);

INSERT INTO dq_source_manifest VALUES
    ('W1','A',6,'SRC-W1-A-V1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:25:00+07'),
    ('W1','B',6,'SRC-W1-B-V1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:25:00+07'),
    ('W2','A',6,'SRC-W2-A-V1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:25:00+07'),
    ('W2','B',6,'SRC-W2-B-V1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:25:00+07');
~~~

`expected_unique` is an **independently verified source expectation**, and must not be derived via `COUNT(*)` from the target under check. In production, you also need expected ID sets/checksums, source partitions, CDC offsets, revision/lineage, and confirmation that the manifest has actually finalized. Two different ID sets can both have count = 6, so count equality alone **is not enough to confirm source completeness**.

### 4.2. Generating 24 Logical Events

~~~sql
CREATE TEMP TABLE dq_orders AS
WITH grid AS (
    SELECT
        n,
        CASE
            WHEN n<=12 THEN 'W1'
            ELSE 'W2'
        END AS window_id,
        CASE
            WHEN n BETWEEN 1 AND 6
              OR n BETWEEN 13 AND 18 THEN 'A'
            ELSE 'B'
        END AS tenant_id,
        CASE
            WHEN n<=12 THEN DATE '2026-12-09'
            ELSE DATE '2026-12-10'
        END AS event_date
    FROM generate_series(1,24) AS x(n)
)
SELECT
    g.n,
    'E' || LPAD(g.n::text,3,'0') AS event_id,
    g.window_id,
    g.tenant_id,
    CASE WHEN g.n IN (6,18)
         THEN 'CANCELLED'
         ELSE 'SETTLED'
    END AS order_status,
    CASE
        WHEN g.n IN (2,6,15,18,21) THEN NULL::text
        WHEN g.n=10 THEN 'CB99'
        WHEN g.n=14 THEN 'CA99'
        WHEN g.tenant_id='A' THEN 'CA01'
        ELSE 'CB01'
    END AS customer_id,
    CASE
        WHEN g.n IN (6,18) THEN NULL::numeric
        WHEN g.n=4 THEN -50::numeric
        WHEN g.n IN (12,24) THEN 0::numeric
        WHEN g.n=16 THEN -10::numeric
        WHEN g.n=7 THEN 80::numeric
        WHEN g.n=17 THEN 120::numeric
        ELSE 100::numeric
    END AS amount,
    CASE WHEN g.n IN (6,18)
         THEN NULL::numeric
         ELSE 100::numeric
    END AS ledger_amount,
    CASE
        WHEN g.n IN (6,18,11) THEN NULL::text
        WHEN g.n=5 THEN 'XXX'
        WHEN g.n=19 THEN 'EUR'
        ELSE 'VND'
    END AS currency,
    CASE
        WHEN g.n IN (8,9) THEN 'ORD-B-W1-DUP'
        WHEN g.n IN (22,23) THEN 'ORD-B-W2-DUP'
        ELSE 'ORD-' || LPAD(g.n::text,3,'0')
    END AS business_order_key,
    (g.event_date::text || ' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN g.n=3 THEN
            TIMESTAMPTZ '2026-12-09 09:18:00+07'
        WHEN g.n=20 THEN
            TIMESTAMPTZ '2026-12-10 09:17:00+07'
        WHEN g.n=23 THEN
            TIMESTAMPTZ '2026-12-10 09:15:00+07'
        ELSE
            (g.event_date::text || ' 09:08:00+07')
                ::timestamptz
    END AS received_at
FROM grid g;
~~~

`dq_orders` is expected to have 24 events with unique `event_id` values, with 6 records in each of the four `window_id×tenant_id` groups. `business_order_key` has two **duplicate groups** in tenant B across two different windows. Matching order keys across two tenants or two windows are not necessarily duplicates: the **business namespace** must be stated explicitly.

### 4.3. Checking Source and Grain Before Computing Rates

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS received_rows,
    COUNT(DISTINCT event_id) AS unique_events,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS eligible_business_orders
FROM dq_orders
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    m.window_id,m.tenant_id,m.expected_unique,
    COUNT(o.event_id) AS observed_rows,
    COUNT(DISTINCT o.event_id) AS observed_unique,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN COUNT(o.event_id)<>m.expected_unique
          OR COUNT(DISTINCT o.event_id)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_coverage_state
FROM dq_source_manifest m
LEFT JOIN dq_orders o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
GROUP BY
    m.window_id,m.tenant_id,m.expected_unique,
    m.finalized_at,m.assessment_as_of
ORDER BY m.window_id,m.tenant_id;
~~~

All four groups are expected to have `received_rows=unique_events=6`; `eligible_business_orders` are **5, 6, 5, 6**, respectively. All four source coverage results are `SOURCE_COUNT_RECONCILED`. Because a `LEFT JOIN` from the manifest is used, a tenant/window with zero target rows **still appears** in the report.

**Warning:** A `LEFT JOIN` produces **one row with NULLs on the right-hand side** even when no matching record exists. `COUNT(*)` would count that placeholder row. You must use `COUNT(o.event_id)` or a non-NULL target key. If the manifest itself is missing an expected row, detect the missing manifest entry from an expected source-scopes matrix rather than only joining existing manifest rows.

---

## 5. PostgreSQL: Authoritative Reference Sources and the Rule Catalog

### 5.1. Looking Up by the Right Tenant and Event Time

~~~sql
CREATE TEMP TABLE dq_customer_reference (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    is_active boolean NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_reference VALUES
    ('A','CA01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('A','CA02',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','CB01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','CB02',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_reference_snapshots (
    window_id text PRIMARY KEY,
    reference_snapshot_id text NOT NULL,
    finalized boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_reference_snapshots VALUES
    ('W1','REF-W1-V1',TRUE,
     TIMESTAMPTZ '2026-12-09 09:11:00+07'),
    ('W2','REF-W2-V1',TRUE,
     TIMESTAMPTZ '2026-12-10 09:11:00+07');
~~~

The `finalized=TRUE` state is a **fixture assumption**. In production, the master system may update late, have effective-dated parents, CDC corrections, or multiple recorded-at versions. A reference lookup returning `NULL` when the snapshot is incomplete **is not sufficient evidence to conclude the source key is invalid**: mark it `UNKNOWN_REFERENCE` and HOLD the affected scope.

### 5.2. Catalog of 7 Rules Independent of Execution Results

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text PRIMARY KEY,
    dimension text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    effective_from timestamptz NOT NULL
);

INSERT INTO dq_rule_catalog VALUES
    ('R_CUSTOMER_REQUIRED','COMPLETENESS','rule-v1',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_AMOUNT_POSITIVE','VALIDITY','rule-v1',
     TRUE,'payments-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CURRENCY_ALLOWED','VALIDITY','rule-v1',
     FALSE,'commerce-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_LEDGER_MATCH','ACCURACY','rule-v1',
     TRUE,'payments-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUSTOMER_REFERENCE','CONSISTENCY','rule-v1',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_ORDER_KEY_UNIQUE','UNIQUENESS','rule-v1',
     FALSE,'orders-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_RECEIVED_WITHIN_SLA','TIMELINESS','rule-v1',
     FALSE,'pipeline-oncall',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

Do not assume a rule is “approved” merely because it exists in SQL. The example assumes `rule-v1` has been approved by its owner. A real system requires an **approval record, eligibility version, source/ref version, effective interval, scope, and test evidence**. When changing a rule, **preserve the old version** rather than updating the predicate and reusing the same `rule_version` on historical data.

### 5.3. Why JOIN Results Alone Are Not Enough

Suppose `dq_customer_reference` contains **two active records with the same key** (if a production composite effective-time design does not enforce non-overlap); a JOIN can **duplicate the event**, artificially inflating `COUNT(*)`, `SUM(amount)`, and finding counts. You must:

- Check uniqueness/temporal overlap of the parent at `(tenant_id,customer_id,business_valid_time)`.
- Check `COUNT(DISTINCT event_id)` when you need the count of affected business keys.
- Use a semi-join (`EXISTS`) when only asking “does a valid parent exist?”, rather than joining to fetch all parent rows.
- Maintain an `AMBIGUOUS_REFERENCE` state if multiple parent candidates break correctness, rather than using `DISTINCT` to hide the anomaly.
- Never join solely on `customer_id` while dropping tenant, or use the latest reference for historical events.

---

## 6. PostgreSQL: Generating **168 Verdicts** with Explicit Statuses

### 6.1. Computing the Duplicate Group Feature at the Right Grain

~~~sql
CREATE TEMP VIEW dq_order_features AS
SELECT
    o.*,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
    ) OVER (
        PARTITION BY
            o.window_id,o.tenant_id,o.business_order_key
    ) AS settled_key_group_size
FROM dq_orders o;
~~~

In group `tenant B / W1 / ORD-B-W1-DUP`, there are **2 SETTLED rows** (E008/E009); similarly, E022/E023 in W2. Every member of a duplicate group is marked `FAIL` for the uniqueness rule, resulting in **4 failed records** rather than just **2 groups**. If you want the count of **extra duplicates** instead of violated records, a separate metric must be explicitly defined (e.g., a group of size 2 has 1 extra record).

### 6.2. Computing Each Verdict Once and Unpivoting to Long Form

~~~sql
CREATE TEMP VIEW dq_rule_verdicts AS
WITH base AS (
    SELECT
        o.*,
        rs.reference_snapshot_id,
        rs.finalized AS reference_finalized,
        m.source_snapshot_id,
        m.assessment_as_of,
        ref.customer_id AS matched_customer_id,
        ref.is_active AS matched_customer_active
    FROM dq_order_features o
    JOIN dq_source_manifest m
      ON m.window_id=o.window_id
     AND m.tenant_id=o.tenant_id
    LEFT JOIN dq_reference_snapshots rs
      ON rs.window_id=o.window_id
    LEFT JOIN dq_customer_reference ref
      ON ref.tenant_id=o.tenant_id
     AND ref.customer_id=o.customer_id
     AND o.event_time>=ref.valid_from
     AND o.event_time<ref.valid_to
)
SELECT
    b.window_id,b.tenant_id,b.event_id,
    b.order_status,b.source_snapshot_id,
    b.reference_snapshot_id,b.assessment_as_of,
    r.rule_id,r.dimension,r.rule_version,
    r.hard_block,r.rule_owner,
    v.verdict
FROM base b
CROSS JOIN LATERAL (
    VALUES
    (
        'R_CUSTOMER_REQUIRED',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.customer_id IS NULL
              OR BTRIM(b.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_AMOUNT_POSITIVE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.amount IS NULL OR b.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_CURRENCY_ALLOWED',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.currency IS NULL
              OR b.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_LEDGER_MATCH',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN b.amount IS DISTINCT FROM b.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_CUSTOMER_REFERENCE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.customer_id IS NULL
              OR BTRIM(b.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN b.reference_finalized IS DISTINCT FROM TRUE
                THEN 'UNKNOWN'
            WHEN b.matched_customer_id IS NULL
              OR b.matched_customer_active IS DISTINCT FROM TRUE
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_ORDER_KEY_UNIQUE',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.business_order_key IS NULL
                THEN 'FAIL'
            WHEN b.settled_key_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'R_RECEIVED_WITHIN_SLA',
        CASE
            WHEN b.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN b.event_time IS NULL
              OR b.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN b.received_at >
                  b.event_time + INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END
    )
) AS v(rule_id,verdict)
JOIN dq_rule_catalog r
  ON r.rule_id=v.rule_id
 AND r.effective_from<=b.event_time;
~~~

**This structure separates three stages:**

1. **Features**: identify key groups, manifest source, and tenant/effective-time-matched reference.
2. **Rule predicates**: each rule returns exactly one of `PASS/FAIL/UNKNOWN/NOT_APPLICABLE` with explicit applicability.
3. **Aggregate/report**: aggregate only after rule outcomes are transparent.

Here `JOIN dq_rule_catalog` corresponds to an **approved rule version** in the fixture. In production, that join must never be allowed to silently drop rules that should have run: you need an **expected rule × scope/window coverage query** that checks the right effective version and blocks when a rule is missing or suspended.

### 6.3. Verifying All 24 × 7 Rows and Each Status

~~~sql
SELECT
    verdict,
    COUNT(*) AS verdict_rows
FROM dq_rule_verdicts
GROUP BY verdict
ORDER BY verdict;

SELECT
    COUNT(*) AS total_verdicts,
    COUNT(DISTINCT event_id) AS distinct_events,
    COUNT(DISTINCT rule_id) AS rule_count
FROM dq_rule_verdicts;

-- Must not have multiple rows for the same event/rule.
SELECT window_id,tenant_id,event_id,rule_id,
       COUNT(*) AS duplicates
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,event_id,rule_id
HAVING COUNT(*)<>1;
~~~

Expected results:

| Verdict | Row count |
| --- | ---: |
| **PASS** | **126** |
| **FAIL** | **25** |
| **UNKNOWN** | **0** |
| **NOT_APPLICABLE** | **17** |
| **Total** | **168** |

The duplicate check must return **0 rows**. If the total is below 168, it may be due to dropped source events, missing rule registry rows, join/effective-time filtering out data, or a job that did not run. If higher, investigate duplicate sources, reference fanout, or multiplied rule versions.

### 6.4. Checking All Rule Names and Dimensions Explicitly

~~~sql
SELECT
    rule_id,dimension,rule_version,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count
FROM dq_rule_verdicts
GROUP BY rule_id,dimension,rule_version
ORDER BY rule_id;
~~~

Expected:

| Rule ID | PASS | FAIL | UNKNOWN | N/A | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REQUIRED | **19** | **3** | 0 | 2 | 22 |
| R_AMOUNT_POSITIVE | **18** | **4** | 0 | 2 | 22 |
| R_CURRENCY_ALLOWED | **19** | **3** | 0 | 2 | 22 |
| R_LEDGER_MATCH | **16** | **6** | 0 | 2 | 22 |
| R_CUSTOMER_REFERENCE | **17** | **2** | 0 | **5** | **19** |
| R_ORDER_KEY_UNIQUE | **18** | **4** | 0 | 2 | 22 |
| R_RECEIVED_WITHIN_SLA | **19** | **3** | 0 | 2 | 22 |
| **Total** | **126** | **25** | **0** | **17** | **151** |

**Explanation of the FK denominator:** 2 CANCELLED orders and 3 SETTLED orders missing `customer_id` are **N/A for the parent-existence check**; do not call them “FK PASS,” and do not double-count them as “orphans.” The customer-required rule separately captures the 3 missing-key failures.

## 7. Measuring Pass Rates with `FILTER`, `SUM(CASE)`, and `AVG`

### 7.1. `FILTER`: The Clear Approach in PostgreSQL

~~~sql
SELECT
    rule_id,dimension,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible_count,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_verdicts
GROUP BY rule_id,dimension
ORDER BY rule_id;
~~~

When UNKNOWN = 0, `verified_pass_share_pct` is the rule's pass rate over eligible units. If UNKNOWN > 0, it is only the **verified PASS share** over all eligible units, not an estimate of true quality for the unverified records.

| Rule | PASS / Eligible | Rate |
| --- | --- | ---: |
| R_CUSTOMER_REQUIRED | 19/22 | **86.36%** |
| R_AMOUNT_POSITIVE | 18/22 | **81.82%** |
| R_CURRENCY_ALLOWED | 19/22 | **86.36%** |
| R_LEDGER_MATCH | 16/22 | **72.73%** |
| R_CUSTOMER_REFERENCE | 17/19 | **89.47%** |
| R_ORDER_KEY_UNIQUE | 18/22 | **81.82%** |
| R_RECEIVED_WITHIN_SLA | 19/22 | **86.36%** |

Do not use “Validity 81.82%” to represent the entire Validity dimension: `R_AMOUNT_POSITIVE` and `R_CURRENCY_ALLOWED` are **two different rules** and can both FAIL on the same record. Producing a dimension score requires clearly defining grain, overlap, version, weights, and hard vetoes.

### 7.2. Equivalent Approach Using `SUM(CASE WHEN...)`

~~~sql
SELECT
    rule_id,
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS pass_count,
    SUM(CASE WHEN verdict='FAIL' THEN 1 ELSE 0 END)
        AS fail_count,
    SUM(CASE WHEN verdict='UNKNOWN' THEN 1 ELSE 0 END)
        AS unknown_count,
    SUM(CASE
        WHEN verdict IN ('PASS','FAIL','UNKNOWN')
            THEN 1 ELSE 0
    END) AS eligible_count,
    ROUND(
        100.0*
        SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        /NULLIF(
            SUM(CASE
                WHEN verdict IN ('PASS','FAIL','UNKNOWN')
                    THEN 1 ELSE 0
            END),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_verdicts
GROUP BY rule_id
ORDER BY rule_id;
~~~

Results must match `FILTER`. `CASE` is suitable when porting to a SQL dialect that does not yet support `FILTER`. Avoid `SUM(CASE WHEN ... THEN 1 END)` without handling `NULL` on empty sets, and avoid `WHERE verdict='PASS'` before `GROUP BY` because that strips FAIL/UNKNOWN from the denominator.

### 7.3. `AVG` Is Concise but Evaluates Only Classified Rows

~~~sql
SELECT
    rule_id,
    ROUND(
        100.0*AVG(CASE
            WHEN verdict='PASS' THEN 1.0
            WHEN verdict='FAIL' THEN 0.0
            ELSE NULL
        END),2
    ) AS observed_pass_pct,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_count
FROM dq_rule_verdicts
GROUP BY rule_id;
~~~

In the fixture, `observed_pass_pct` equals the `FILTER` rate because UNKNOWN = 0. However, `AVG` **ignores** UNKNOWN/N/A; if evidence disappears, the percentage can go up even though actual quality has not improved. Always pair it with `unknown_count`, `evaluated_count`, and a quality gate. PostgreSQL does not accept `AVG(boolean)` directly; `COUNT(verdict='PASS')` is also wrong because it counts FALSE as a non-NULL value.

### 7.4. Zero Denominator Is Its Own State

~~~sql
WITH only_na AS (
    SELECT 'NOT_APPLICABLE'::text AS verdict
)
SELECT
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE verdict IN ('PASS','FAIL','UNKNOWN')
        )=0 THEN 'NO_ELIGIBLE'
        ELSE 'HAS_ELIGIBLE'
    END AS state
FROM only_na;
~~~

Result: `eligible=0`, rate **NULL**, state **NO_ELIGIBLE**. `NULLIF(denominator,0)` prevents division-by-zero errors, but it **is not enough**: the pipeline must persist the state rather than calling `COALESCE(NULL,100)` to report good quality. When the source is not yet final or the job did not run, `NO_ELIGIBLE` must likewise never be inferred from an empty table.

---

## 8. Building Metrics with Denominators, UNKNOWN, and Control States

### 8.1. Count First, Compute Rates Second

~~~sql
CREATE TEMP VIEW dq_rule_counts AS
SELECT
    window_id,tenant_id,rule_id,
    dimension,rule_version,
    BOOL_OR(hard_block) AS hard_block,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_count
FROM dq_rule_verdicts
GROUP BY
    window_id,tenant_id,rule_id,
    dimension,rule_version;

CREATE TEMP VIEW dq_rule_metrics AS
SELECT
    c.*,
    (c.pass_count+c.fail_count+c.unknown_count)
        AS eligible_count,
    (c.pass_count+c.fail_count)
        AS classified_count,
    ROUND(
        100.0*c.pass_count
        /NULLIF(
            c.pass_count+c.fail_count+c.unknown_count,0
        ),2
    ) AS verified_pass_share_pct,
    ROUND(
        100.0*c.pass_count
        /NULLIF(c.pass_count+c.fail_count,0),2
    ) AS observed_pass_pct,
    CASE
        WHEN c.verdict_rows<>(
            c.pass_count+c.fail_count
            +c.unknown_count+c.not_applicable_count
        ) THEN 'BLOCK_COUNT_INVARIANT'
        WHEN c.pass_count+c.fail_count+c.unknown_count=0
            THEN 'NO_ELIGIBLE'
        WHEN c.unknown_count>0
            THEN 'HOLD_EVIDENCE'
        WHEN c.fail_count=0
            THEN 'PASS'
        WHEN c.hard_block
            THEN 'BLOCK'
        ELSE 'REVIEW'
    END AS rule_decision
FROM dq_rule_counts c;
~~~

**Distinctions:**

- `verified_pass_share_pct` includes UNKNOWN in eligible, representing the **confirmed PASS share**.
- `observed_pass_pct` includes only verified PASS/FAIL, and thus **is not sufficient to certify overall quality** if UNKNOWN > 0.
- `NO_ELIGIBLE` differs from `PASS` and from `NOT_EVALUATED`.
- `rule_decision='REVIEW'` for soft rules with FAIL is an illustrative policy. Production may have minimum counts, thresholds, and separate approvals without deleting original findings.
- `hard_block` comes from the rule catalog/risk level, not inferred from percentages.

### 8.2. Computing 28 Metric Rows by Scope

~~~sql
SELECT
    window_id,tenant_id,rule_id,rule_version,
    pass_count,fail_count,unknown_count,
    not_applicable_count,eligible_count,
    verified_pass_share_pct,observed_pass_pct,
    rule_decision
FROM dq_rule_metrics
ORDER BY window_id,tenant_id,rule_id;

SELECT
    COUNT(*) AS metric_rows,
    SUM(pass_count) AS pass_total,
    SUM(fail_count) AS fail_total,
    SUM(unknown_count) AS unknown_total,
    SUM(not_applicable_count) AS na_total,
    SUM(eligible_count) AS eligible_total
FROM dq_rule_metrics;
~~~

Expected: **4 scopes × 7 rules = 28 metric rows**; totals **PASS 126, FAIL 25, UNKNOWN 0, N/A 17, eligible 151**. If the SUM of count components does not equal total verdict rows, there is a bug in metric logic or an unexpected status value.

~~~sql
SELECT
    window_id,tenant_id,rule_id
FROM dq_rule_metrics
WHERE verdict_rows<>pass_count+fail_count
                    +unknown_count+not_applicable_count;
~~~

Expected result: **0 rows**. This conservation check must be paired with rule-execution coverage; if an entire rule fails to run, the remaining metric rows can still satisfy count conservation perfectly.

---

## 9. Window/Tenant Rates and Overall Rates Must Be Properly Weighted

### 9.1. Computing Rates from Additive Numerators and Denominators

~~~sql
SELECT
    window_id,tenant_id,
    SUM(pass_count) AS passes,
    SUM(fail_count) AS failures,
    SUM(unknown_count) AS unknown,
    SUM(eligible_count) AS eligible_rule_observations,
    ROUND(
        100.0*SUM(pass_count)
        /NULLIF(SUM(eligible_count),0),2
    ) AS rule_observation_pass_pct
FROM dq_rule_metrics
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

| Window | Tenant | PASS | FAIL | Eligible rule observations | PASS % |
| --- | --- | ---: | ---: | ---: | ---: |
| W1 | A | **29** | **5** | **34** | **85.29%** |
| W1 | B | **35** | **7** | **42** | **83.33%** |
| W2 | A | **29** | **5** | **34** | **85.29%** |
| W2 | B | **33** | **8** | **41** | **80.49%** |
| **Total** | | **126** | **25** | **151** | **83.44%** |

`R_CUSTOMER_REFERENCE` has N/A when `customer_id` is missing, so W2/B has **41** eligible rule observations, not 42. `SUM(pass_count) / SUM(eligible_count)` is the rate over **rule evaluations**; it is not the clean-order rate.

### 9.2. `GROUPING SETS`: Reporting by Window and Total

~~~sql
SELECT
    CASE WHEN GROUPING(window_id)=1
         THEN '(ALL_WINDOWS)'
         ELSE window_id
    END AS window_scope,
    CASE WHEN GROUPING(tenant_id)=1
         THEN '(ALL_TENANTS)'
         ELSE tenant_id
    END AS tenant_scope,
    SUM(pass_count) AS passes,
    SUM(fail_count) AS failures,
    SUM(eligible_count) AS eligible,
    ROUND(
        100.0*SUM(pass_count)
        /NULLIF(SUM(eligible_count),0),2
    ) AS verified_pass_share_pct
FROM dq_rule_metrics
GROUP BY GROUPING SETS (
    (window_id,tenant_id),
    (window_id),
    ()
)
ORDER BY window_scope,tenant_scope;
~~~

W1 total: **64/76 = 84.21%**; W2: **62/75 = 82.67%**; overall: **126/151 = 83.44%**. This produces **seven rows**: four tenant/window rows, two window subtotals, and one grand total. `GROUPING(...)` distinguishes subtotals from underlying NULL data, avoiding mislabeling them as “ALL.”

### 9.3. Example Showing Why `AVG(pct)` Is Not the Global Pass Rate

~~~sql
WITH groups AS (
    SELECT 'A'::text AS label,99 AS passed,100 AS eligible
    UNION ALL
    SELECT 'B',1,10
)
SELECT
    ROUND(AVG(100.0*passed/eligible),2)
        AS unweighted_macro_pct,
    ROUND(
        100.0*SUM(passed)/NULLIF(SUM(eligible),0),2
    ) AS population_weighted_pct
FROM groups;
~~~

Result: **54.50%** as an unweighted average of the two rates, versus **90.91%** across the whole population (100 PASS / 110 eligible). A macro-average can be valid when each tenant should carry equal weight, **but it must be named accurately**. If the goal is the PASS rate over all eligible units, divide total numerator by total denominator; do not average rounded percentages.

## 10. Clean Record Rate Differs from Per-Rule Pass Rate

### 10.1. Counting FAIL Findings and Distinct Affected IDs

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS rule_finding_occurrences,
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM dq_rule_verdicts
WHERE verdict='FAIL'
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    COUNT(*) FILTER (WHERE verdict='FAIL')
        AS rule_findings,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS unique_affected_events
FROM dq_rule_verdicts;
~~~

Results:

| Window | Tenant | FAIL findings | Distinct affected IDs |
| --- | --- | ---: | ---: |
| W1 | A | **5** | **4** |
| W1 | B | **7** | **6** |
| W2 | A | **5** | **4** |
| W2 | B | **8** | **6** |
| **Total** | | **25** | **20** |

Four events with invalid amounts also fail the ledger check; E023 both duplicates a key and arrives late. Hence **25 rule violations across 20 logical events**, not 25 failing orders. In production data, `event_id` may only be unique within a tenant/source; in that case, the distinct business grain must be a **versioned composite identity**, never merging two customers from different tenants that share the same ID.

### 10.2. Counting SETTLED Orders Passing All Required Rules

~~~sql
CREATE TEMP VIEW dq_event_quality AS
SELECT
    window_id,tenant_id,event_id,
    COUNT(*) AS rule_evaluations,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed_rules,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed_rules,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_rules,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable_rules
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,event_id;

SELECT
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
    ) AS eligible_orders,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
          AND q.rule_evaluations=7
          AND q.failed_rules=0
          AND q.unknown_rules=0
    ) AS all_rules_clean_orders,
    COUNT(*) FILTER (
        WHERE o.order_status='SETTLED'
          AND q.failed_rules>0
    ) AS affected_orders,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE o.order_status='SETTLED'
              AND q.rule_evaluations=7
              AND q.failed_rules=0
              AND q.unknown_rules=0
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE o.order_status='SETTLED'
            ),0
        ),2
    ) AS all_rules_clean_pct
FROM dq_orders o
LEFT JOIN dq_event_quality q
  ON q.window_id=o.window_id
 AND q.tenant_id=o.tenant_id
 AND q.event_id=o.event_id;
~~~

Results: **22 eligible orders**, **20 affected**, **2 all-rules-clean** (`E001` and `E013`), rate **2/22 ≈ 9.09%**. Do not confuse this with the 126/151 ≈ 83.44% pass rate computed over individual rule evaluations.

Checking `q.rule_evaluations=7` prevents an event with only **one** passing rule result from being treated as “passing all rules.” In production, derive `expected_rules` from **approved rule assignments by scope/version/effective time** rather than hardcoding `7`.

### 10.3. `BOOL_AND` and the Unexecuted-Rule Trap

~~~sql
SELECT
    event_id,
    BOOL_AND(
        verdict IN ('PASS','NOT_APPLICABLE')
    ) AS no_fail_or_unknown_in_observed_rows
FROM dq_rule_verdicts
GROUP BY event_id;
~~~

Here `BOOL_AND` only tells you that **the verdict rows currently present** all passed or were not applicable. If 6 out of 7 rules did not run and one rule passed, it still evaluates to TRUE. Confirming an order is all-rules-clean requires checking the **source manifest, expected rule set, rule execution coverage, and UNKNOWN count**, not just `BOOL_AND`.

### 10.4. Do Not Forget CANCELLED Records and Missing Records

The two CANCELLED events `E006`/`E018` each have seven N/A verdicts and do not belong in the denominator of 22 SETTLED orders. If `BOOL_AND` checks `PASS or NOT_APPLICABLE`, both would appear “free of FAIL”; they **must not be counted in the clean SETTLED numerator**. Likewise, a logical event missing from the target source will have **no verdict rows**, and must be caught using the independent manifest.

---

## 11. Controlling JOIN Fanout, Missing Rules, and Missing Source Data

### 11.1. A Bad JOIN Can Multiply Row Counts

~~~sql
WITH fake_reference_versions AS (
    SELECT 'CA01'::text AS customer_id,
           'r1'::text AS version
    UNION ALL
    SELECT 'CA01','r2'
),
joined AS (
    SELECT
        o.event_id,o.customer_id,
        f.version
    FROM dq_orders o
    JOIN fake_reference_versions f
      ON f.customer_id=o.customer_id
    WHERE o.event_id='E001'
)
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT event_id) AS distinct_orders
FROM joined;
~~~

Result: **2 joined rows**, but **1 distinct order**. `SUM(o.amount)` after a JOIN can also be doubled. In production, verify:

- Do the business grain and JOIN keys properly include `tenant_id`, source/version, and `event_time`?
- Does the reference master contain duplicate rows or overlapping validity intervals?
- When only checking parent existence, can you use `EXISTS` (semi-join) instead of joining and returning all candidates?
- If a parent has multiple candidates, should you emit `AMBIGUOUS_REFERENCE` and HOLD?
- Can a unique constraint be enforced at the reference effective-date scope?

`COUNT(DISTINCT ...)` prevents double-counting within **a single metric**, but it does not fix broken JOINs, wrong `SUM(amount)` totals, or unclear business identity rules.

### 11.2. Building the Matrix of Mandatory Rules to Execute

~~~sql
WITH expected AS (
    SELECT
        m.window_id,m.tenant_id,r.rule_id
    FROM dq_source_manifest m
    CROSS JOIN dq_rule_catalog r
    WHERE r.effective_from<=
        CASE WHEN m.window_id='W1'
            THEN TIMESTAMPTZ '2026-12-09 09:00:00+07'
            ELSE TIMESTAMPTZ '2026-12-10 09:00:00+07'
        END
)
SELECT
    e.window_id,e.tenant_id,e.rule_id,
    'MISSING_RULE_MEASUREMENT' AS issue
FROM expected e
LEFT JOIN dq_rule_metrics x
  ON x.window_id=e.window_id
 AND x.tenant_id=e.tenant_id
 AND x.rule_id=e.rule_id
WHERE x.rule_id IS NULL
ORDER BY e.window_id,e.tenant_id,e.rule_id;
~~~

Expected: **0 missing rows**. There are **4 scopes × 7 rules = 28 expected measurements**. In production, this matrix needs rule assignments by tenant, dataset, business use case, applicability, and rule version; expectations must never be generated **from the measurement table itself**, which may have already dropped a rule.

### 11.3. Joining the Manifest and Results by Scope Without Multiplying the Denominator

~~~sql
CREATE TEMP VIEW dq_scope_coverage AS
WITH observed AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT event_id) AS source_unique_ids
    FROM dq_orders
    GROUP BY window_id,tenant_id
),
evaluated AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(DISTINCT event_id) AS events_with_verdicts
    FROM dq_rule_verdicts
    GROUP BY window_id,tenant_id
),
expected_rules AS (
    SELECT COUNT(*) AS required_rule_count
    FROM dq_rule_catalog
    WHERE rule_version='rule-v1'
)
SELECT
    m.window_id,m.tenant_id,
    m.source_snapshot_id,m.expected_unique,
    COALESCE(o.source_rows,0) AS source_rows,
    COALESCE(o.source_unique_ids,0)
        AS source_unique_ids,
    COALESCE(v.verdict_rows,0) AS verdict_rows,
    COALESCE(v.events_with_verdicts,0)
        AS events_with_verdicts,
    r.required_rule_count,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN COALESCE(o.source_rows,0)<>m.expected_unique
          OR COALESCE(o.source_unique_ids,0)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COVERAGE'
        WHEN COALESCE(v.events_with_verdicts,0)
                 <>m.expected_unique
          OR COALESCE(v.verdict_rows,0)
                 <>m.expected_unique*r.required_rule_count
            THEN 'HOLD_RULE_EXECUTION_COVERAGE'
        ELSE 'COVERED'
    END AS coverage_state
FROM dq_source_manifest m
LEFT JOIN observed o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
LEFT JOIN evaluated v
  ON v.window_id=m.window_id
 AND v.tenant_id=m.tenant_id
CROSS JOIN expected_rules r;

SELECT *
FROM dq_scope_coverage
ORDER BY window_id,tenant_id;
~~~

Result: all four scopes are **COVERED**. Each scope has **6 received rows, 6 unique events, 42 verdicts, 7 required rules**. You still need the **one verdict per `(event_id,rule_id)`** check from section 6.3; having 42 rows alone is not enough if one rule was dropped and another rule was duplicated.

A `LEFT JOIN` from the manifest preserves scopes that had expected source data but zero target rows. If the manifest **itself is missing a scope**, check against an **expected tenants/partitions** list maintained outside the current manifest.

### 11.4. How to Handle Coverage Discrepancies

If coverage is anything other than `COVERED`:

1. Confirm that the manifest and source event ID set/offsets are independent and finalized.
2. Check for missing/duplicate business IDs, raw retries, and CDC revisions.
3. Check rule coverage by assignment/version; a rule timeout may leave no rows behind.
4. Check whether a reference JOIN multiplied events or rules.
5. Check UNKNOWN status and evidence quorum; do not silently fill in 0 FAIL.
6. Block publishing the affected scope according to risk.
7. Fix missing evidence or reprocess idempotently.
8. Reconcile before and after from the same source version and retain the audit trail.

**Do not use `COALESCE(missing_metric,0)` as proof of “no errors.”** Coalescing observed row counts for display can be valid; the decision state must still reflect **missing rule/source evidence**.

---

## 12. Combining Pass Rates with Quality Gates

### 12.1. Hard Vetoes and Soft Triage Are Two Distinct Decisions

If data belongs to a P0 critical CDE, a single **verified hard-rule violation** can trigger `BLOCK_PUBLISH` even when the pass rate in that scope is very high. From a monitoring perspective, soft rules can trigger `WATCH/REVIEW` based on rates or counts to manage notifications; that does not mean failing records may be published as clean data.

A gate must evaluate separately:

- **Source coverage** against the manifest.
- **Required rule execution coverage** and effective versions.
- **UNKNOWN evidence**, including ledger/reference/timestamps.
- **Verified hard-rule failures** on critical CDEs.
- **Soft failures** and quarantine/correction requirements.
- **Consumer approval** if partial publish is used.
- Audit trail of original/corrected snapshots and SLA breaches.

### 12.2. Scope-Level SQL Gate

~~~sql
CREATE TEMP VIEW dq_scope_quality_gate AS
WITH findings AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS all_failures,
        COUNT(DISTINCT event_id) FILTER (
            WHERE verdict='FAIL'
        ) AS affected_events,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown_evaluations,
        COUNT(*) FILTER (
            WHERE hard_block AND verdict='FAIL'
        ) AS hard_failures
    FROM dq_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    c.window_id,c.tenant_id,c.coverage_state,
    f.all_failures,f.affected_events,
    f.unknown_evaluations,f.hard_failures,
    CASE
        WHEN COALESCE(f.hard_failures,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN c.coverage_state<>'COVERED'
          OR COALESCE(f.unknown_evaluations,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(f.all_failures,0)>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_scope_coverage c
LEFT JOIN findings f
  ON f.window_id=c.window_id
 AND f.tenant_id=c.tenant_id;

SELECT *
FROM dq_scope_quality_gate
ORDER BY window_id,tenant_id;
~~~

Expected:

| Window | Tenant | FAIL findings | Affected IDs | Hard findings | Publication gate |
| --- | --- | ---: | ---: | ---: | --- |
| W1 | A | **5** | **4** | **2** | **BLOCK_PUBLISH** |
| W1 | B | **7** | **6** | **3** | **BLOCK_PUBLISH** |
| W2 | A | **5** | **4** | **3** | **BLOCK_PUBLISH** |
| W2 | B | **8** | **6** | **2** | **BLOCK_PUBLISH** |

Total of **10 hard findings across 6 unique payment events** (E004, E007, E012, E016, E017, E024). Every scope has hard errors, so all four gates are BLOCK regardless of the pass rate. If a scope has both a verified hard failure and other UNKNOWNs, the primary gate remains BLOCK, but it must **retain the UNKNOWN flag** rather than pretending all evidence was complete.

**Illustrative policy:** here the hard veto takes precedence over `HOLD_EVIDENCE` so that confirmed critical failures are not masked. Organizations may define different status codes, but **publishing without sufficient evidence must not be allowed**.

### 12.3. One Rule Passing Does Not Mean the Dataset Passes

For example, `R_CUSTOMER_REFERENCE` in W2/B has **5 PASS / 5 eligible** because E021 (missing ID) is **N/A for FK** (and FAIL for customer-required). Even though this rule achieves **100% over eligible**, scope W2/B is still BLOCK because E024 fails amount/ledger. Never use the status of a single rule to approve an entire pipeline.

### 12.4. Storing Provenance in Metric Outputs

~~~text
DATA_QUALITY / CONDITIONAL_AGGREGATE_METRIC
dataset=orders_fixture
scope=W2/tenant_B
source_snapshot_id=SRC-W2-B-V1
rule_id=R_CUSTOMER_REFERENCE
rule_version=rule-v1
quality_dimension=CONSISTENCY
grain=logical_order_event
eligibility=SETTLED_WITH_CUSTOMER_ID
reference_snapshot_id=REF-W2-V1
reference_finalized=TRUE
assessment_as_of=2026-12-10T09:25:00+07:00
source_expected_unique=6
population=6
eligible=5
pass=5
fail=0
unknown=0
not_applicable=1
verified_pass_share_pct=100.00
rule_decision=PASS
scope_publication_gate=BLOCK_PUBLISH
gate_reason=R_AMOUNT_POSITIVE_AND_R_LEDGER_MATCH_FAILURES
~~~

Each metric record should contain `source_ref/rule_ref/owner/as_of` and the raw counts so others can recompute it. Do not put payloads containing PII, payment cards, or account secrets into public telemetry; detailed evidence should use opaque references and ACLs. When a rule or policy changes, record a **new version** and preserve historical metrics instead of making dashboards “improve” by altering definitions.

## 13. Java 17: Recomputing All Metrics from Input Data

The Java snippet below does not read results from SQL. It **generates the same 24 events per the casebook**, identifies duplicate groups itself, evaluates all seven rules with the exact eligibility logic, and compares against **declared oracle expected counts**. This catches bugs such as **counting FALSE with COUNT**, **forgetting NULL**, **counting an event multiple times**, **dropping FK N/A**, or **changing tenant/window scopes**.

**Limitations:** This is a pure Java 17 program illustrating logic, not a production streaming/batch implementation. It does not connect to real authoritative sources, manage effective-dated multi-version references, handle transaction checkpoints, enforce role approvals, or validate business truth. Agreement between SQL and Java is not enough to prove business requirements are right; owner review and independent golden cases are still required.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class ConditionalAggregateDataQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Rule(
        String id, String dimension, boolean hardBlock
    ) {}

    record Order(
        int n, String id, String window, String tenant,
        String status, String customerId,
        BigDecimal amount, BigDecimal ledgerAmount,
        String currency, String businessKey,
        Instant eventTime, Instant receivedAt
    ) {}

    static final List<Rule> RULES = List.of(
        new Rule("R_CUSTOMER_REQUIRED","COMPLETENESS",false),
        new Rule("R_AMOUNT_POSITIVE","VALIDITY",true),
        new Rule("R_CURRENCY_ALLOWED","VALIDITY",false),
        new Rule("R_LEDGER_MATCH","ACCURACY",true),
        new Rule("R_CUSTOMER_REFERENCE","CONSISTENCY",false),
        new Rule("R_ORDER_KEY_UNIQUE","UNIQUENESS",false),
        new Rule("R_RECEIVED_WITHIN_SLA","TIMELINESS",false)
    );

    static class Counts {
        int pass, fail, unknown, na;
        void add(Verdict v) {
            switch (v) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> na++;
            }
        }
        int eligible() {
            return pass + fail + unknown;
        }
        int total() {
            return eligible() + na;
        }
        int[] asArray() {
            return new int[]{pass,fail,unknown,na};
        }
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal n(String value) {
        return new BigDecimal(value);
    }

    static String eventId(int n) {
        return String.format(Locale.ROOT,"E%03d",n);
    }

    static Order event(int i) {
        String w = i<=12 ? "W1" : "W2";
        String tenant = (i>=1 && i<=6)
                      || (i>=13 && i<=18)
            ? "A" : "B";
        String day = w.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        String status = (i==6 || i==18)
            ? "CANCELLED" : "SETTLED";

        String customer;
        if (Set.of(2,6,15,18,21).contains(i))
            customer = null;
        else if (i==10)
            customer = "CB99";
        else if (i==14)
            customer = "CA99";
        else
            customer = tenant.equals("A")
                ? "CA01" : "CB01";

        BigDecimal amount;
        BigDecimal ledger;
        if (status.equals("CANCELLED")) {
            amount = null;
            ledger = null;
        } else {
            ledger = n("100");
            if (i==4) amount = n("-50");
            else if (i==12 || i==24)
                amount = n("0");
            else if (i==16) amount = n("-10");
            else if (i==7) amount = n("80");
            else if (i==17) amount = n("120");
            else amount = n("100");
        }

        String currency = (i==6 || i==18 || i==11)
            ? null : (i==5 ? "XXX"
                : i==19 ? "EUR" : "VND");

        String orderKey;
        if (i==8 || i==9)
            orderKey = "ORD-B-W1-DUP";
        else if (i==22 || i==23)
            orderKey = "ORD-B-W2-DUP";
        else
            orderKey = eventId(i).replace("E","ORD-");

        String receiveClock = i==3 ? "02:18:00Z"
            : i==20 ? "02:17:00Z"
            : i==23 ? "02:15:00Z"
            : "02:08:00Z";

        return new Order(
            i,eventId(i),w,tenant,status,
            customer,amount,ledger,currency,orderKey,
            Instant.parse(day+"T02:00:00Z"),
            Instant.parse(day+"T"+receiveClock)
        );
    }

    static List<Order> sourceEvents() {
        return java.util.stream.IntStream
            .rangeClosed(1,24)
            .mapToObj(
                ConditionalAggregateDataQuality::event
            )
            .toList();
    }

    static Map<String,Integer> duplicateGroupSizes(
        List<Order> source
    ) {
        Map<String,Integer> result = new HashMap<>();
        for (Order e : source) {
            if (!"SETTLED".equals(e.status())) continue;
            String key = e.window()+"|"+e.tenant()
                       +"|"+e.businessKey();
            result.merge(key,1,Integer::sum);
        }
        return result;
    }

    static Verdict eval(
        Order e,Rule r,
        Map<String,Integer> groups,
        boolean referenceFinalized
    ) {
        if (!"SETTLED".equals(e.status()))
            return Verdict.NOT_APPLICABLE;

        return switch (r.id()) {
            case "R_CUSTOMER_REQUIRED" ->
                e.customerId()==null
                || e.customerId().trim().isEmpty()
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_AMOUNT_POSITIVE" ->
                e.amount()==null
                || e.amount().signum()<=0
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_CURRENCY_ALLOWED" ->
                e.currency()==null
                || !Set.of("VND","USD")
                    .contains(e.currency())
                    ? Verdict.FAIL : Verdict.PASS;

            case "R_LEDGER_MATCH" ->
                e.ledgerAmount()==null
                    ? Verdict.UNKNOWN
                    : e.amount()==null
                        || e.amount().compareTo(
                            e.ledgerAmount()
                        )!=0
                        ? Verdict.FAIL : Verdict.PASS;

            case "R_CUSTOMER_REFERENCE" -> {
                if (e.customerId()==null
                     || e.customerId().trim().isEmpty())
                    yield Verdict.NOT_APPLICABLE;
                if (!referenceFinalized)
                    yield Verdict.UNKNOWN;
                boolean exists = (e.tenant().equals("A")
                    && Set.of("CA01","CA02")
                        .contains(e.customerId()))
                    || (e.tenant().equals("B")
                    && Set.of("CB01","CB02")
                        .contains(e.customerId()));
                yield exists ? Verdict.PASS : Verdict.FAIL;
            }

            case "R_ORDER_KEY_UNIQUE" -> {
                if (e.businessKey()==null)
                    yield Verdict.FAIL;
                String key = e.window()+"|"+e.tenant()
                           +"|"+e.businessKey();
                yield groups.getOrDefault(key,0)>1
                    ? Verdict.FAIL : Verdict.PASS;
            }

            case "R_RECEIVED_WITHIN_SLA" ->
                e.eventTime()==null || e.receivedAt()==null
                    ? Verdict.UNKNOWN
                    : e.receivedAt().isAfter(
                        e.eventTime().plus(
                            Duration.ofMinutes(10)
                        )
                    )
                        ? Verdict.FAIL : Verdict.PASS;

            default -> throw new IllegalArgumentException(
                "UNKNOWN_RULE_"+r.id()
            );
        };
    }

    static String rate(int pass,int eligible) {
        if (eligible==0) return "N/A";
        return String.format(
            Locale.ROOT,"%.2f%%",
            100.0*pass/eligible
        );
    }

    public static void main(String[] args) {
        List<Order> rows = sourceEvents();
        Map<String,Integer> duplicateGroups =
            duplicateGroupSizes(rows);

        require(rows.size()==24,"SOURCE_NOT_24");
        require(RULES.size()==7,"RULES_NOT_7");

        Map<String,Integer> sourceCounts = new TreeMap<>();
        Map<String,Counts> scopeCounts = new TreeMap<>();
        Map<String,Counts> ruleCounts = new TreeMap<>();
        Map<String,Counts> scopeRuleCounts = new TreeMap<>();
        Map<String,Integer> failedById = new HashMap<>();
        Map<String,Integer> evaluatedById = new HashMap<>();
        Map<String,Integer> hardByScope = new HashMap<>();

        Counts all = new Counts();
        int settled=0;
        for (Order o : rows) {
            String scope = o.window()+"|"+o.tenant();
            sourceCounts.merge(scope,1,Integer::sum);
            if ("SETTLED".equals(o.status())) settled++;

            for (Rule r : RULES) {
                Verdict v = eval(o,r,duplicateGroups,true);
                all.add(v);
                ruleCounts.computeIfAbsent(
                    r.id(),k->new Counts()
                ).add(v);
                scopeCounts.computeIfAbsent(
                    scope,k->new Counts()
                ).add(v);
                scopeRuleCounts.computeIfAbsent(
                    scope+"|"+r.id(),k->new Counts()
                ).add(v);
                evaluatedById.merge(o.id(),1,Integer::sum);
                if (v==Verdict.FAIL) {
                    failedById.merge(o.id(),1,Integer::sum);
                    if (r.hardBlock())
                        hardByScope.merge(
                            scope,1,Integer::sum
                        );
                }
            }
        }

        require(settled==22,"SETTLED_NOT_22");
        require(sourceCounts.size()==4,"SOURCE_SCOPES");
        for (int count : sourceCounts.values())
            require(count==6,"SOURCE_MANIFEST_EXPECTED_6");

        require(
            all.pass==126 && all.fail==25
            && all.unknown==0 && all.na==17
            && all.eligible()==151
            && all.total()==168,
            "GLOBAL_METRIC_MISMATCH"
        );

        // Golden oracle for 7 rules: PASS, FAIL, UNKNOWN, N/A.
        Map<String,int[]> expectedRule = Map.of(
            "R_CUSTOMER_REQUIRED",new int[]{19,3,0,2},
            "R_AMOUNT_POSITIVE",new int[]{18,4,0,2},
            "R_CURRENCY_ALLOWED",new int[]{19,3,0,2},
            "R_LEDGER_MATCH",new int[]{16,6,0,2},
            "R_CUSTOMER_REFERENCE",new int[]{17,2,0,5},
            "R_ORDER_KEY_UNIQUE",new int[]{18,4,0,2},
            "R_RECEIVED_WITHIN_SLA",new int[]{19,3,0,2}
        );
        for (Rule r : RULES) {
            Counts actual = ruleCounts.get(r.id());
            require(
                Arrays.equals(
                    actual.asArray(),expectedRule.get(r.id())
                ),
                "RULE_MISMATCH_"+r.id()
            );
            System.out.printf(
                Locale.ROOT,
                "%s PASS=%d FAIL=%d UNKNOWN=%d N_A=%d "
                +"ELIGIBLE=%d PASS_PCT=%s%n",
                r.id(),actual.pass,actual.fail,
                actual.unknown,actual.na,
                actual.eligible(),
                rate(actual.pass,actual.eligible())
            );
        }

        // Oracle for four scopes: PASS/FAIL/eligible, hard fail count.
        Map<String,int[]> expectedScope = Map.of(
            "W1|A",new int[]{29,5,34,2},
            "W1|B",new int[]{35,7,42,3},
            "W2|A",new int[]{29,5,34,3},
            "W2|B",new int[]{33,8,41,2}
        );
        for (Map.Entry<String,int[]> entry :
                expectedScope.entrySet()) {
            Counts actual=scopeCounts.get(entry.getKey());
            int[] target=entry.getValue();
            require(
                actual.pass==target[0]
                && actual.fail==target[1]
                && actual.eligible()==target[2]
                && hardByScope.getOrDefault(
                    entry.getKey(),0
                )==target[3],
                "SCOPE_MISMATCH_"+entry.getKey()
            );
            System.out.printf(
                Locale.ROOT,
                "%s PASS=%d FAIL=%d ELIGIBLE=%d "
                +"HARD=%d GATE=BLOCK_PUBLISH%n",
                entry.getKey(),actual.pass,actual.fail,
                actual.eligible(),target[3]
            );
        }

        require(
            scopeRuleCounts.size()==28,
            "EXPECTED_28_METRICS"
        );
        require(
            evaluatedById.size()==24
            && evaluatedById.values().stream()
                .allMatch(n->n==7),
            "RULE_COVERAGE_INCOMPLETE"
        );
        require(
            failedById.size()==20,
            "DISTINCT_AFFECTED_NOT_20"
        );

        Set<String> cleanIds = new HashSet<>();
        for (Order o : rows) {
            if ("SETTLED".equals(o.status())
                    && !failedById.containsKey(o.id()))
                cleanIds.add(o.id());
        }
        require(
            cleanIds.equals(Set.of("E001","E013")),
            "CLEAN_ID_SET_MISMATCH"
        );

        // UNKNOWN must not be turned into PASS.
        Order withMissingLedger = new Order(
            1,"E001","W1","A","SETTLED",
            "CA01",n("100"),null,"VND","ORD-001",
            Instant.parse("2026-12-09T02:00:00Z"),
            Instant.parse("2026-12-09T02:08:00Z")
        );
        Rule ledgerRule = RULES.stream().filter(
            r->r.id().equals("R_LEDGER_MATCH")
        ).findFirst().orElseThrow();
        require(
            eval(withMissingLedger,ledgerRule,
                duplicateGroups,true)==Verdict.UNKNOWN,
            "MISSING_TRUTH_NOT_UNKNOWN"
        );

        Rule fkRule=RULES.stream().filter(
            r->r.id().equals("R_CUSTOMER_REFERENCE")
        ).findFirst().orElseThrow();
        require(
            eval(rows.get(0),fkRule,duplicateGroups,false)
                ==Verdict.UNKNOWN,
            "UNFINALIZED_REFERENCE_NOT_UNKNOWN"
        );
        require(
            eval(rows.get(1),fkRule,duplicateGroups,true)
                ==Verdict.NOT_APPLICABLE,
            "MISSING_ID_FK_SHOULD_BE_NA"
        );

        // Quality rate cannot substitute for a hard veto.
        require(
            hardByScope.values().stream()
                .allMatch(n->n>0),
            "HARD_GATE_NOT_BLOCKED"
        );

        System.out.println(
            "SOURCE=24 SETTLED=22 CANCELLED=2"
        );
        System.out.printf(
            Locale.ROOT,
            "VERDICTS=%d PASS=%d FAIL=%d UNKNOWN=%d "
            +"NA=%d RULE_PASS_SHARE=%s%n",
            all.total(),all.pass,all.fail,
            all.unknown,all.na,
            rate(all.pass,all.eligible())
        );
        System.out.println(
            "DISTINCT_AFFECTED=20 CLEAN_SETTLED=2 "
            +"CLEAN_RATE="+rate(2,22)
        );
        System.out.println("ALL_FIXTURE_ASSERTIONS_PASS");
    }
}
~~~

### 13.1. Expected Java Output

~~~text
R_CUSTOMER_REQUIRED PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
R_AMOUNT_POSITIVE PASS=18 FAIL=4 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=81.82%
R_CURRENCY_ALLOWED PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
R_LEDGER_MATCH PASS=16 FAIL=6 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=72.73%
R_CUSTOMER_REFERENCE PASS=17 FAIL=2 UNKNOWN=0 N_A=5 ELIGIBLE=19 PASS_PCT=89.47%
R_ORDER_KEY_UNIQUE PASS=18 FAIL=4 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=81.82%
R_RECEIVED_WITHIN_SLA PASS=19 FAIL=3 UNKNOWN=0 N_A=2 ELIGIBLE=22 PASS_PCT=86.36%
SOURCE=24 SETTLED=22 CANCELLED=2
VERDICTS=168 PASS=126 FAIL=25 UNKNOWN=0 NA=17 RULE_PASS_SHARE=83.44%
DISTINCT_AFFECTED=20 CLEAN_SETTLED=2 CLEAN_RATE=9.09%
ALL_FIXTURE_ASSERTIONS_PASS
~~~

The four scope lines preceding the summary lines do not have a fixed order due to `Map.of`; the program verifies the contents of all four scopes:

| Scope | PASS | FAIL | Eligible | Hard finding count |
| --- | ---: | ---: | ---: | ---: |
| W1/A | 29 | 5 | 34 | 2 |
| W1/B | 35 | 7 | 42 | 3 |
| W2/A | 29 | 5 | 34 | 3 |
| W2/B | 33 | 8 | 41 | 2 |

**Do not use Java to generate expected outputs from its own actual output.** The `expectedRule` and `expectedScope` arrays must be reviewed against an independent business contract. If SQL and Java share the same misunderstanding of “SETTLED” or effective-dated references, their outputs will match while data is still misclassified. What is also needed are owner-approved golden inputs/outputs and real data with truth provenance.

### 13.2. Parity Checks Beyond Totals Alone

When running PostgreSQL and Java side by side in a test environment, compare:

1. **Input IDs and source snapshots**: 24 logical events, 6 per scope, 2 canceled.
2. **Exact event×rule verdict set**: not just the total 168, because two errors could cancel out.
3. **Customer FK applicability**: n2/n15/n21 are N/A for reference, FAIL for required.
4. **Uniqueness groups**: E008/E009 and E022/E023, in the right tenant/window namespace.
5. **Ledger mismatch**: 6 FAILs, including all 4 amount-invalid orders; do not infer accuracy from validity.
6. **Timeliness**: offset-aware timestamps, strict `>` at the 10-minute boundary.
7. **NULL/UNKNOWN**: missing truth and unfinalized reference must HOLD.
8. **Per-rule denominator** and scope aggregates with exact numerators/denominators.
9. **Distinct affected event IDs**: 20, clean SETTLED 2.
10. **Hard gates**: all 4 scopes BLOCK due to verified amount/ledger failures.
11. **Policy/reference version**: do not compare two evaluations with different effective definitions as if they were identical.
12. **Lineage** from metric back to source/mapping/rule/owner and consumer permissions.

**SQL/Java note:** `String.trim()` and PostgreSQL `BTRIM` are not completely identical for Unicode whitespace. `BigDecimal` uses `compareTo` instead of `equals` to compare monetary values independently of scale (`100` vs `100.00`); production must define currency units, precision, and rounding explicitly.

## 14. Testing Insufficient-Evidence Scenarios Without Modifying the Main Fixture

### 14.1. Unfinalized W2 Reference Snapshot

A safe experiment is to create a **shadow verdict** directly inside a query to simulate W2 reference data lacking evidence, instead of running an `UPDATE` on the authoritative table used by the lesson.

~~~sql
WITH shadow AS (
    SELECT
        rule_id,window_id,event_id,
        CASE
            WHEN window_id='W2'
             AND rule_id='R_CUSTOMER_REFERENCE'
             AND verdict IN ('PASS','FAIL')
                THEN 'UNKNOWN'
            ELSE verdict
        END AS shadow_verdict
    FROM dq_rule_verdicts
)
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE shadow_verdict='PASS'
    ) AS confirmed_pass,
    COUNT(*) FILTER (
        WHERE shadow_verdict='FAIL'
    ) AS confirmed_fail,
    COUNT(*) FILTER (
        WHERE shadow_verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE shadow_verdict='NOT_APPLICABLE'
    ) AS na,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE shadow_verdict='PASS'
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE shadow_verdict IN ('PASS','FAIL')
            ),0
        ),2
    ) AS observed_pass_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE shadow_verdict='PASS'
        ) /NULLIF(
            COUNT(*) FILTER (
                WHERE shadow_verdict IN (
                    'PASS','FAIL','UNKNOWN'
                )
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM shadow
WHERE rule_id='R_CUSTOMER_REFERENCE'
GROUP BY rule_id;
~~~

Simulated expectation:

| Rule | PASS | FAIL | UNKNOWN | N/A | Observed PASS % | Verified PASS share % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REFERENCE | **9** | **1** | **9** | **5** | **90.00%** | **47.37%** |

Before the simulation, the FK reference rule had **17 PASS / 2 FAIL / 0 UNKNOWN**, a PASS rate of **89.47%**. After losing W2 evidence, confirmed PASS drops to 9; the **90% observed pass rate** appears to rise slightly, yet the proven PASS share over all eligible units is only **9/19 ≈ 47.37%**. Do **not** claim quality improved. The decision must be **HOLD_EVIDENCE** for the portion depending on the unfinalized W2 reference (or BLOCK if an independent verified hard failure exists).

**Key point:** UNKNOWN does not mean FAIL, nor does it mean PASS. When reference authority is insufficient, do not label unverified keys as `REFERENCE_NOT_FOUND`.

### 14.2. A Completely Missing Source Event: Invisible to Rule Metrics

Suppose the target drops `E024` before rule verdicts are computed. If you only scan what remains, E024's hard failures vanish from the dashboard; this is why an independent manifest is mandatory.

~~~sql
WITH simulated_target AS (
    SELECT *
    FROM dq_orders
    WHERE event_id<>'E024'
),
observed AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) AS target_rows,
        COUNT(DISTINCT event_id) AS unique_ids
    FROM simulated_target
    GROUP BY window_id,tenant_id
)
SELECT
    m.window_id,m.tenant_id,
    m.expected_unique,
    COALESCE(o.target_rows,0) AS target_rows,
    COALESCE(o.unique_ids,0) AS target_unique,
    CASE
        WHEN COALESCE(o.unique_ids,0)<m.expected_unique
            THEN 'BLOCK_SOURCE_MISSING'
        WHEN COALESCE(o.target_rows,0)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT'
        ELSE 'SOURCE_COUNT_MATCH'
    END AS simulated_coverage
FROM dq_source_manifest m
LEFT JOIN observed o
  ON o.window_id=m.window_id
 AND o.tenant_id=m.tenant_id
ORDER BY m.window_id,m.tenant_id;
~~~

Expected: only **W2/B** shows `expected_unique=6`, `target_rows=5`, `target_unique=5`, and `BLOCK_SOURCE_MISSING`; the other three groups match. Do **not** alter the main data: this is a shadow CTE for learning how to detect gaps.

Note: matching the expected source count is still not sufficient. You could simultaneously miss one expected ID and receive one ID not belonging to the manifest, so production requires **reconciling exact ID sets/checksums and window/source partitions**.

### 14.3. Accuracy Depends on an Independent Source of Truth

In the fixture, `ledger_amount` is assumed authoritative. If the ledger is not finalized or a mismatch stems from an unrecorded currency conversion:

- Do not treat `amount=ledger_amount` as proof of accuracy if both were computed by the same flawed pipeline.
- Do not treat `amount IS DISTINCT FROM ledger_amount` as an **order-source defect** if the error actually lies in the ledger/reference.
- Report `UNKNOWN_EVIDENCE` and coordinate with the authoritative source owner.
- For monetary values, record **currency, unit, scale, rounding policy, business valid time, and ledger version**.
- Reconciling `SUM(amount)` totals also requires grouping properly by currency/tenant/period rather than adding different currencies together.

**Design anti-pattern:** boosting the accuracy pass rate by replacing `ledger_amount` with the `amount` from the source under check. Reconciliation will “PASS 100%,” while losing all independence.

---

## 15. Tracking Trends and Rule/Denominator Changes Over Time

### 15.1. Window Functions to Compare W1 and W2 for a Rule

~~~sql
WITH per_window AS (
    SELECT
        window_id,rule_id,
        SUM(pass_count) AS passed,
        SUM(fail_count) AS failed,
        SUM(unknown_count) AS unknown,
        SUM(eligible_count) AS eligible
    FROM dq_rule_metrics
    GROUP BY window_id,rule_id
),
rates AS (
    SELECT
        *,
        ROUND(
            100.0*passed/NULLIF(eligible,0),2
        ) AS verified_pass_pct
    FROM per_window
)
SELECT
    window_id,rule_id,passed,failed,unknown,eligible,
    verified_pass_pct,
    LAG(verified_pass_pct) OVER (
        PARTITION BY rule_id ORDER BY window_id
    ) AS previous_pass_pct,
    verified_pass_pct
       -LAG(verified_pass_pct) OVER (
            PARTITION BY rule_id ORDER BY window_id
        ) AS change_percentage_points
FROM rates
ORDER BY rule_id,window_id;
~~~

Selected expected figures:

| Rule | W1 PASS / Eligible | W2 PASS / Eligible | Interpretation |
| --- | --- | --- | --- |
| CUSTOMER_REQUIRED | **10/11 = 90.91%** | **9/11 = 81.82%** | W2 has one additional FAIL on the same eligible count. |
| CURRENCY_ALLOWED | **9/11 = 81.82%** | **10/11 = 90.91%** | W2 has fewer currency violations. |
| LEDGER_MATCH | **8/11 = 72.73%** | **8/11 = 72.73%** | Equal rates do not prove the same IDs failed. |
| CUSTOMER_REFERENCE | **9/10 = 90.00%** | **8/9 = 88.89%** | Denominator shifted due to missing IDs; do not ignore that. |
| RECEIVED_WITHIN_SLA | **10/11 = 90.91%** | **9/11 = 81.82%** | One additional late event in W2. |

Because the fixture keeps rule/source/ref versions fixed, rates are technically comparable. In production, check **composition shifts, tenant/source mix, traffic volume, eligibility drift, late data, and change logs** before attributing a difference to a root cause.

### 15.2. Separating Alert Definitions from Error Records

Example soft policy for `R_CURRENCY_ALLOWED`: raise REVIEW when there are **at least 2 FAILs** and the **FAIL rate is ≥10% of eligible** in a window. Every FAIL is still persisted, even below the threshold.

~~~sql
WITH per_window AS (
    SELECT
        window_id,
        SUM(fail_count) AS fail_count,
        SUM(eligible_count) AS eligible_count
    FROM dq_rule_metrics
    WHERE rule_id='R_CURRENCY_ALLOWED'
    GROUP BY window_id
)
SELECT
    window_id,fail_count,eligible_count,
    ROUND(
        100.0*fail_count
        /NULLIF(eligible_count,0),2
    ) AS fail_pct,
    CASE
        WHEN eligible_count=0
            THEN 'NO_ELIGIBLE'
        WHEN fail_count=0
            THEN 'PASS'
        WHEN fail_count>=2
         AND fail_count::numeric*100
                >= eligible_count::numeric*10
            THEN 'REVIEW'
        ELSE 'WATCH'
    END AS alert_state
FROM per_window
ORDER BY window_id;
~~~

Expected: W1 `2/11 ≈ 18.18%` ⇒ **REVIEW**; W2 `1/11 ≈ 9.09%` ⇒ **WATCH**. The fact that W2 is below the notification threshold **does not permit publishing** record E019 with an invalid currency. If publishing partially, define the excluded records, consumer acceptance, and correction path.

**Note on threshold comparisons:** use **unrounded integer/numeric values** when comparing against thresholds. A displayed rate of `9.995%` may round to `10.00%`, which does not mean it has crossed the 10% threshold. Round only after computing the decision.

### 15.3. Fixed-Policy Replay Is Essential When Rule Versions Change

Suppose the currency whitelist changes from `VND/USD` to `VND/USD/EUR`. E019 will flip `FAIL→PASS` solely due to the **new policy**, not because the source fixed its data. You must:

1. Store `R_CURRENCY_ALLOWED:v1` and `:v2` with effective intervals.
2. Compare the **same source snapshot and same eligible set** under both rule versions.
3. Record `policy_version, authoritative approval, event-time/as-of` in the metric.
4. Never overwrite v1 verdicts just to make history look “cleaner.”
5. Distinguish between changes in **actual source quality** and changes in **definition/scope**.
6. Verify downstream consumers contractually accept `EUR`.
7. Run v2 in shadow/canary mode; promote to production only after approval.

An alert or dashboard using `LAST_VALUE` or filtering on `MAX(rule_version)` across all history without bridging can distort trends. When evidence is insufficient to replay under the same policy, mark it **COMPARABILITY_LIMITED**.

### 15.4. Incremental Streaming/Batch: Never Simply Add New FAIL Counts

When CDC updates E004 from `-50` to `100`, both `R_AMOUNT_POSITIVE` and `R_LEDGER_MATCH` must transition `FAIL→PASS`. A pipeline that only runs `SUM(new_failure_flag)` on update events will leave the old failure stuck in the aggregate. You must **retract the old contribution** and add the new contribution keyed by `event_id,rule_id,revision` with transactional checkpoints.

For uniqueness, deleting E008 from a duplicate group changes **E009**'s verdict even though E009's payload did not change. For FKs, updating a reference snapshot can affect many child records. Therefore, use:

- Current state keyed by event ID/revision and rule version.
- Dependency invalidation by key-group/parent.
- Authoritative source manifests and checkpoint offsets.
- Periodic full-vs-incremental reconciliations.
- Idempotent outputs and dead-letter/error correction.
- Audits of original/corrected rates and timeliness breaches.

**Do not fabricate “higher pass rate today” by mixing records from two different rule versions** without recording scope and a policy bridge.

---

## 16. SQL Performance and Safety at Scale

### 16.1. Compute Features Once and Aggregate Multiple Metrics

The `dq_rule_verdicts` design lets a single **long-form** set of outcomes drive multiple reports. Available techniques include:

- **A single base scan** to compute multiple normalized fields.
- **Conditional aggregates** with `FILTER` to compute multiple counters in one `GROUP BY`.
- **CTEs/materialized intermediates** for expensive source/reference joins.
- **Partition pruning** by window/tenant; indexing business keys for uniqueness.
- **Pre-aggregation** by rule/version/scope before serving dashboards.
- **Incremental updates** for changed records and dependency groups, with proper checkpoints/retractions.
- **Full audit/rebuild** whenever the source manifest or state is untrustworthy.

Logically, `SUM(CASE...)` and `FILTER` usually express the same aggregation. **There is no universal rule that `FILTER` is always faster than `CASE`**; the planner, predicate selectivity, physical layout, and data determine performance. Prioritize correct, reviewable syntax first, then measure on a representative workload.

### 16.2. When Is `COUNT(DISTINCT)` Expensive or Wrong?

`COUNT(DISTINCT event_id)` may require hashing/sorting and substantial memory, yet you must not replace it with `COUNT(*)` just to save resources when the business grain differs. Alternatives include:

- Deduplicate by stable logical key before rule evaluation.
- Enforce unique constraints/indexes at the ingestion boundary.
- Maintain per-key state/aggregates with CDC revisions/retractions.
- Use approximate distinct sketches only if **the objective tolerates error** and error bounds are disclosed.
- Periodically reconcile exact full counts in critical scopes.

An approximate distinct sketch cannot prove there are **zero P0 duplicates**. Accuracy/alert and publication gate costs must be separated before optimizing.

### 16.3. Reproducible PostgreSQL Benchmarks

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,tenant_id,rule_id,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passes,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failures
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,rule_id;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,tenant_id,rule_id,
    SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)
        AS passes,
    SUM(CASE WHEN verdict='FAIL' THEN 1 ELSE 0 END)
        AS failures
FROM dq_rule_verdicts
GROUP BY window_id,tenant_id,rule_id;
~~~

`EXPLAIN ANALYZE` **actually executes the query**; run it only in an authorized test environment. A 24-event fixture is far too small to draw throughput conclusions for millions of rows. With more representative data, record configuration, indexes, warm/cold cache state, bytes scanned, CPU, memory/hash spills, p95 latency, concurrent workloads, and **metric parity results**. Never claim a strategy is “x times faster” without measuring it.

### 16.4. Separating Correctness Controls from Performance

An optimization passes only when:

1. Source snapshot, rules, reference version, and as-of timestamp are identical.
2. Source logical event counts and expected IDs are preserved without loss.
3. Every required event/rule has a verdict at the exact grain.
4. Pass/fail/unknown/N/A counts and distinct affected ID sets match the oracle.
5. Hard quality gates are never relaxed or skipped.
6. Resource and time usage are measured honestly, including state/checkpoint/recovery.
7. Rollback plans and owner approval are in place whenever results change.

If a hash join multiplies rows and makes a query “fast but wrong,” it is not an optimization. If pushing sampling before a hard FK check reduces I/O while hiding orphans, the quality gate loses its purpose.

## 17. Testing Conditional Logic and Aggregation Before Decision-Making

### 17.1. Key Golden Test Cases

| Case | Scenario | Expected result |
| --- | --- | --- |
| G01 | 24 logical source events, two canceled. | Source 24, SETTLED 22, CANCELLED 2. |
| G02 | 7 rules applied to 24 events. | **168 verdicts**, no missing or multiplied events/rules. |
| G03 | E002 has `customer_id` NULL. | Required FAIL, FK NOT_APPLICABLE. |
| G04 | E006 is CANCELLED. | 7 NOT_APPLICABLE, excluded from SETTLED denominator. |
| G05 | E004 amount = -50, ledger = 100. | Amount FAIL + ledger FAIL, one affected ID. |
| G06 | E007 amount = 80, ledger = 100. | Amount PASS, ledger FAIL. |
| G07 | E011 currency = NULL. | Currency FAIL (not UNKNOWN due to SQL NOT IN). |
| G08 | E010 `customer_id` = CB99. | FK FAIL because ref is finalized and ID does not exist. |
| G09 | E014 `customer_id` = CA99. | FK FAIL in tenant A. |
| G10 | E008 and E009 duplicate business key. | Two failed records, one duplicate group. |
| G11 | E022/E023 duplicate key in W2/B. | Two failed records; E023 is also late. |
| G12 | E003 received at 09:18, event at 09:00. | Timeliness FAIL. |
| G13 | A record received at exactly 09:10. | PASS when policy is received ≤ event + 10m. |
| G14 | A record received at 09:10:00.001. | FAIL under strict `> 10m` condition. |
| G15 | Complete reference snapshot. | R_CUSTOMER_REFERENCE: 17 PASS, 2 FAIL, 5 N/A. |
| G16 | Unfinalized W2 reference. | 9 UNKNOWN in W2 for FK eligible. |
| G17 | E024 missing from target. | W2/B source gap: expected 6, observed 5. |
| G18 | `COUNT(verdict='PASS')`. | Must not be reported as pass count. |
| G19 | `SUM(CASE WHEN ... THEN 1 END)` on empty group. | Can be NULL; handle empty state explicitly. |
| G20 | `NULLIF(eligible,0)`. | Rate is NULL, metric state NO_ELIGIBLE. |
| G21 | Rule observations. | PASS 126, FAIL 25, UNKNOWN 0, N/A 17. |
| G22 | Eligible observations. | 151. |
| G23 | Group W1/A. | PASS 29/34, FAIL 5. |
| G24 | Group W1/B. | PASS 35/42, FAIL 7. |
| G25 | Group W2/A. | PASS 29/34, FAIL 5. |
| G26 | Group W2/B. | PASS 33/41, FAIL 8. |
| G27 | Window W1. | PASS 64/76, FAIL 12. |
| G28 | Window W2. | PASS 62/75, FAIL 13. |
| G29 | Entire fixture. | Rule-observation PASS 126/151 ≈ 83.44%. |
| G30 | Unique affected events. | 20 IDs with ≥1 FAIL. |
| G31 | All-rules-clean SETTLED. | Only E001 and E013, 2/22 ≈ 9.09%. |
| G32 | Rule×scope coverage. | 28 expected metric rows, none missing. |
| G33 | Extra reference JOIN candidate. | `COUNT(*)=2`, distinct event = 1 for E001. |
| G34 | Hard findings across 4 scopes. | 2, 3, 3, 2 ⇒ all four BLOCK. |
| G35 | Unfinalized W1/B source manifest. | HOLD_SOURCE_NOT_FINAL/HOLD_EVIDENCE. |
| G36 | Missing ledger truth on E001. | R_LEDGER_MATCH UNKNOWN, not PASS. |
| G37 | Metric has only NOT_APPLICABLE. | Eligible 0, rate NULL, NO_ELIGIBLE. |
| G38 | Expected rule did not run in job. | RULE_NOT_EVALUATED, not full PASS. |
| G39 | Two events with same ID in different tenants. | Do not merge when business grain is tenant + ID. |
| G40 | Currency policy v2 allows EUR. | E019 changes verdict by **version**, not source correction. |

### 17.2. SQL Assertions for the Intact Fixture

~~~sql
DO $$
DECLARE
    source_rows integer;
    verdict_rows integer;
    pass_rows integer;
    fail_rows integer;
    unknown_rows integer;
    na_rows integer;
    eligible_rows integer;
    affected_rows integer;
    clean_rows integer;
BEGIN
    SELECT COUNT(*) INTO source_rows
    FROM dq_orders;

    SELECT
        COUNT(*),
        COUNT(*) FILTER (WHERE verdict='PASS'),
        COUNT(*) FILTER (WHERE verdict='FAIL'),
        COUNT(*) FILTER (WHERE verdict='UNKNOWN'),
        COUNT(*) FILTER (WHERE verdict='NOT_APPLICABLE')
    INTO
        verdict_rows,pass_rows,fail_rows,unknown_rows,na_rows
    FROM dq_rule_verdicts;

    SELECT SUM(eligible_count) INTO eligible_rows
    FROM dq_rule_metrics;

    SELECT COUNT(DISTINCT event_id)
    INTO affected_rows
    FROM dq_rule_verdicts
    WHERE verdict='FAIL';

    SELECT COUNT(*)
    INTO clean_rows
    FROM dq_orders o
    JOIN dq_event_quality q
      ON q.window_id=o.window_id
     AND q.tenant_id=o.tenant_id
     AND q.event_id=o.event_id
    WHERE o.order_status='SETTLED'
      AND q.rule_evaluations=7
      AND q.failed_rules=0
      AND q.unknown_rules=0;

    IF source_rows<>24 OR verdict_rows<>168
      OR pass_rows<>126 OR fail_rows<>25
      OR unknown_rows<>0 OR na_rows<>17
      OR eligible_rows<>151
      OR affected_rows<>20 OR clean_rows<>2 THEN
        RAISE EXCEPTION
            'DQ mismatch: src %, verdict %, pass %, fail %, unknown %, na %, eligible %, affected %, clean %',
            source_rows,verdict_rows,pass_rows,fail_rows,
            unknown_rows,na_rows,eligible_rows,
            affected_rows,clean_rows;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_scope_coverage
        WHERE coverage_state<>'COVERED'
    ) THEN
        RAISE EXCEPTION 'Source/rule coverage is incomplete';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_rule_verdicts
        GROUP BY window_id,tenant_id,event_id,rule_id
        HAVING COUNT(*)<>1
    ) THEN
        RAISE EXCEPTION 'Duplicate event-rule verdict';
    END IF;

    RAISE NOTICE
        'DQ fixture verified: 24 source, 168 verdicts, 126 PASS, 25 FAIL, 17 N/A, 20 affected IDs';
END $$;
~~~

This is an **illustrative automated check suite** for learners to run in PostgreSQL after creating all the tables/views above. If the expected fixture changes, update the tests alongside the data contract and evidence—**never delete assertions just to make them PASS**. PostgreSQL runtime was not executed while authoring this lesson.

### 17.3. Mutation Tests: Intentionally Introducing Wrong Counts

Changes that should make the test FAIL:

- `COUNT(verdict='PASS')` instead of `COUNT(*) FILTER (...)`: counts FALSE values too.
- Removing `IS NULL` in the currency check: E011 can slip through.
- Changing `amount IS DISTINCT FROM ledger_amount` to `amount<>ledger_amount`: wrong when NULLs are present.
- Changing `JOIN tenant+customer_id` to joining on `customer_id` alone: allows cross-tenant matches.
- Using `COUNT(*)` after a reference JOIN with duplicate versions.
- Dropping `NOT_APPLICABLE` from metric records, breaking conservation checks.
- Computing `AVG(pass_pct)` across tenants and calling it the population pass rate.
- Removing `NULLIF` when the denominator is 0.
- Defaulting `UNKNOWN` to PASS.
- Skipping expected-rules checks; a rule disappears while the dashboard still looks good.
- Collapsing failed findings into distinct affected IDs without the right logical key.
- Using a current reference lookup to check historical events.
- Relying only on source counts from the target instead of an authoritative manifest.
- Relaxing hard gates to hit a desired dashboard percentage.

**A good test suite** catches at least those mutations that could fabricate artificial quality; beyond that, independent **business golden labels** are needed to verify that predicates match requirements, not just counting arithmetic.

---

## 18. Runbook for Investigating an Anomalous Quality Metric

### 18.1. Case: Pass Rate Drops from W1 to W2

Suppose `R_CUSTOMER_REQUIRED` drops from **90.91%** in W1 to **81.82%** in W2. Do not start by loosening the threshold.

1. Verify **the same rule version**, eligibility, and source window finality.
2. Reconcile `expected source IDs` against received/accepted/quarantined counts.
3. Verify SETTLED = 11 in both windows without mixing in CANCELLED.
4. Inspect specific failing records: E002 in W1; E015 and E021 in W2.
5. Stratify by tenant; the issue may affect only one producer/partition.
6. Check changes in schema aliases, JSON parsers, normalization config, and defaults.
7. Confirm whether the source actually omitted the field or the extractor dropped a field present in the payload.
8. Run SQL profiling for NULL/blank, lengths, patterns, and source versions.
9. If it is a real defect, quarantine/correct per owner and replay idempotently.
10. Reconcile before/after and preserve metric version/time history and consumer impacts.

### 18.2. Case: Observed Rate Rises While UNKNOWN Is High

For example, in Section 14's shadow reference scenario where observed is 90% but verified PASS share is 47.37%:

1. Do **not** conclude the pipeline improved.
2. Identify the unfinalized W2 reference snapshot and the **9 UNKNOWN** eligible records.
3. Record quality outcome `HOLD_EVIDENCE`; do not fill those 9 records as PASS.
4. Check source/ref CDC offsets, effective time, tenant, and authority.
5. Once the reference finalizes, re-evaluate the same source IDs and persist the decision version.
6. Compare confirmed FAILs and consumer impact; do not delete earlier measurement records.
7. Trigger an alert for **DQ control execution/evidence availability**, distinct from source quality alerts.

### 18.3. Case: Report Shows High Rate Yet Consumers Still Receive Bad Data

A report showing `rule-observation pass ≈ 83.44%` does not contradict **20/22 SETTLED orders having ≥1 violation**. Check:

- Is the displayed metric **per-rule observation** or **all-rules-clean orders**?
- Was any rule double-counted, affected by JOIN fanout, or given wrong applicability?
- Does a record carry multiple fail codes while the dashboard shows an ambiguous “score”?
- Were hard vetoes wired into the publication decision?
- Were UNKNOWN, N/A, or NOT_EVALUATED mixed into PASS?
- Is the source manifest missing records that never arrived?
- Does the consumer accept partial/quarantine output, and is there an excluded-key manifest?

Close an incident only when **business truth, rule coverage, source completeness, corrected delivery, and consumer acknowledgement** all have evidence. An acknowledged alert does not mean the data has been fixed.

---

## 19. Common Mistakes

| Mistake | Wrong outcome | How to prevent |
| --- | --- | --- |
| Treating `COUNT(amount>0)` as PASS count. | Counts both non-NULL TRUE and FALSE. | Use `COUNT(*) FILTER` or `SUM(CASE...)`. |
| Filtering `WHERE status='PASS'` before `GROUP BY`. | Drops FAIL/UNKNOWN from the denominator. | Count multiple statuses simultaneously. |
| Using `AVG(CASE ELSE 1)` with UNKNOWN. | Missing evidence turns into PASS. | Separate UNKNOWN and N/A explicitly. |
| Using `AVG(CASE ELSE 0)` with N/A. | N/A is falsely counted as FAIL. | Keep only PASS/FAIL branches with `ELSE NULL` as appropriate. |
| `COALESCE(eligible_pct,NULL)=100`. | Empty population becomes 100% quality. | Keep NULL + NO_ELIGIBLE/HOLD. |
| `COUNT(*)` after `LEFT JOIN` from manifest. | Counts placeholder rows as source rows. | Use `COUNT(o.event_id)`. |
| Checking only received rows without expected counts. | Whole partition lost unnoticed. | Use an independent manifest and source IDs. |
| `COUNT(*)` after joining non-unique reference. | Multiplies findings and amounts. | Enforce primary key/effective-time and fanout QA. |
| Using `DISTINCT` to hide duplicate references. | Leaves reference root cause unaddressed. | Emit AMBIGUOUS_REFERENCE + steward review. |
| Treating NULL FK as PASS because no mismatch occurred. | Hides missing customer IDs. | Required rule FAILs; FK is N/A or UNKNOWN per scope. |
| Treating NULL FK as an orphan FAIL. | Conflates two distinct defects. | Separate applicability. |
| `NOT IN` without `IS NULL`. | Missing currency slips past FAIL. | Use explicit NULL semantics. |
| Comparing rounded percentages against thresholds. | Boundary decisions become wrong. | Compare raw integer/numeric counts. |
| Using integer division. | Produces false 0% rates. | Cast to numeric/decimal before dividing. |
| Unweighted average of group percentages. | Wrong population pass rate. | Use `SUM(numerator)/SUM(denominator)` or label macro-average. |
| Calling `SUM(rule fails)` affected orders. | Double-counts events with multiple failures. | Use `COUNT(DISTINCT ...)` on the right key. |
| One rule PASS ⇒ record is clean. | Ignores unexecuted required rules. | Check expected execution coverage. |
| Counting CANCELLED's N/A as SETTLED PASS. | Artificially inflates clean rate. | Filter/scope by business eligibility first. |
| Using current reference for historical data. | Breaks temporal consistency. | Use effective-dated snapshots. |
| Taking ledger from the source order under check. | Self-validates accuracy without independence. | Use an authoritative truth source. |
| Letting an average quality score override a P0 gate. | Misstates data publication risk. | Keep hard vetoes independent. |
| Changing policy while keeping `rule_version`. | Destroys trend reproducibility. | Use append-only versioned policies. |
| Overwriting old timestamps during backfill. | Erases timeliness breach history. | Track original and corrected event/publish times. |
| Optimizing queries without checking exact keys. | Fast but wrong results. | Run per-event/rule parity tests. |
| Lost reference evidence inflates observed rate. | Dashboard looks “better” due to more UNKNOWNs. | Report verified share and HOLD. |

## 20. Practice Exercises

Run against `dq_orders`, `dq_source_manifest`, `dq_customer_reference`, `dq_reference_snapshots`, `dq_rule_catalog`, and the views created in Sections 4–12. Do not use table/view names outside the fixture. If you modify data to test edge cases, save a snapshot or reinitialize the sample data before checking against the answers.

1. **Definitions:** distinguish population, eligible, and classified PASS/FAIL in a quality rule.
2. **Grain:** why is a logical order event different from a raw message retry?
3. **UNKNOWN:** when source/reference data is incomplete, why not default to FAIL = 0 and PASS = 100%?
4. **N/A:** what is the difference between a missing customer ID and FK checking being not applicable on a missing ID?
5. **Division:** write the PASS rate formula with a zero denominator protected by `NULLIF`.
6. **Count basics:** how do `COUNT(*)` and `COUNT(column)` differ with `NULL`?
7. **Boolean:** why does `COUNT(amount>0)` fail to count only TRUE?
8. **Null comparison:** what does `NULL <> 'VND'` return? Why is `IS NULL` critical for the currency rule?
9. **Conditional SUM:** write `SUM(CASE WHEN verdict='PASS' THEN 1 ELSE 0 END)`.
10. **Conditional COUNT:** write `COUNT(CASE WHEN verdict='FAIL' THEN 1 END)`.
11. **PostgreSQL FILTER:** write `COUNT(*) FILTER (WHERE verdict='UNKNOWN')`.
12. **AVG:** write `AVG(CASE WHEN PASS THEN 1.0 WHEN FAIL THEN 0.0 END)` and explain its denominator.
13. **Data generation:** how many records are in W1/A, W1/B, W2/A, and W2/B?
14. **Eligibility:** how many SETTLED and CANCELLED events are in the fixture?
15. **Source manifest:** why must the expected count be independent of the target?
16. **Source gap:** if E024 is lost, which group has expected 6 but observed 5?
17. **Rule catalog:** list all seven rule IDs and the six quality dimensions covered.
18. **Hard policy:** which two rules have `hard_block=TRUE`, and why?
19. **Missing ID:** name the three event IDs that FAIL customer required.
20. **FK eligibility:** why does `R_CUSTOMER_REFERENCE` have **5 N/A** instead of **2 N/A**?
21. **FK truth:** why do E010 and E014 violate the reference rule? Why does tenant matter?
22. **Amount validity:** list the four IDs with `amount ≤ 0`.
23. **Accuracy:** list the six IDs whose amount differs from ledger.
24. **Currency validity:** how do E005, E011, and E019 fail?
25. **Uniqueness:** name the two duplicate groups and four affected event IDs.
26. **Timeliness:** list the three IDs received past the 10-minute deadline.
27. **One-to-many findings:** why does E004 have two finding occurrences yet only one affected ID?
28. **Total verdict rows:** why is it 24 × 7 = 168 rather than 22 × 7?
29. **Status total:** compute PASS, FAIL, UNKNOWN, and N/A for the entire fixture.
30. **Eligible total:** verify `eligible = pass + fail + unknown = 151`.
31. **Completeness rate:** compute `R_CUSTOMER_REQUIRED` PASS share from 19/22.
32. **Validity rate:** compute `R_AMOUNT_POSITIVE` from 18/22.
33. **Currency rate:** compute `R_CURRENCY_ALLOWED` from 19/22.
34. **Accuracy rate:** compute `R_LEDGER_MATCH` from 16/22.
35. **FK rate:** compute `R_CUSTOMER_REFERENCE` from 17/19.
36. **Uniqueness rate:** compute `R_ORDER_KEY_UNIQUE` from 18/22.
37. **Timeliness rate:** compute `R_RECEIVED_WITHIN_SLA` from 19/22.
38. **Scope rates:** compute PASS/eligible for the four window×tenant groups.
39. **Rollup:** how many PASS/FAIL/eligible observations do W1 and W2 have?
40. **Weighted vs macro:** explain 54.50% and 90.91% in the two-group example.
41. **Record affected:** count distinct event IDs with at least one FAIL.
42. **Record clean:** why do only E001 and E013 pass all SETTLED rules?
43. **Record clean rate:** compare `2/22` with `126/151`. Why can they not share the same label?
44. **Coverage matrix:** how many expected rule×scope pairs exist? How do you detect a missing rule measurement?
45. **JOIN fanout:** for E001 and two reference revisions, what are `COUNT(*)` and the distinct order count?
46. **Missing event:** write a manifest-based query to detect a source scope with 0 target rows.
47. **Zero eligible:** if all verdicts are N/A, can you report 100% PASS?
48. **Reference UNKNOWN:** in the unfinalized W2 shadow scenario, how many UNKNOWNs does FK have?
49. **Observed vs verified:** why does shadow FK show 90% observed yet 47.37% verified share?
50. **Trend:** why did `CUSTOMER_REQUIRED` drop from W1 90.91% to W2 81.82%?
51. **Alert threshold:** with currency rule W1 2/11, W2 1/11, and threshold count 2 + rate 10%, what is each state?
52. **Rule version:** whitelisting EUR flips E019's verdict; is this a source correction?
53. **Hard quality gate:** why do all four scopes BLOCK despite a rule-observation PASS share ≈ 83.44%?
54. **Java parity:** run `ConditionalAggregateDataQuality`; which assertions guard source, rule, scope, and distinct IDs?
55. **Production design:** propose a metric table containing CDE ID, source snapshots, rule version, grain, per-status counts, denominator, evidence owner, coverage, hard gate, and consumer action.
56. **Performance:** compare `FILTER` and `CASE` on representative data without sacrificing correctness, source manifest checks, or memory/spill metrics.
57. **RCA:** if the observed pass rate suddenly rises while the verified share drops, what do you investigate first?
58. **Capstone:** write a report for W2/B including source expected 6, per-rule eligibility, hard/soft findings, distinct affected events, gate, and remediation actions—not just a single overall score.

### Quick Reference Answers

**Source and scope:** 24 source logical events, four groups of 6 each; SETTLED 22 and CANCELLED 2. Each event has 7 verdicts ⇒ **168 rows**. Canceled events contribute **14 N/A**; three IDs missing `customer_id` add **3 N/A on FK**, totaling **17 N/A**.

**Status totals:** **126 PASS, 25 FAIL, 0 UNKNOWN, 17 N/A**, eligible **151**. The number 151 is **22 SETTLED × 6 always-eligible rules + 19 FK eligible = 132 + 19**, not 24 × 7.

**By rule:**

| Rule | PASS | FAIL | Eligible | PASS share |
| --- | ---: | ---: | ---: | ---: |
| R_CUSTOMER_REQUIRED | 19 | 3 | 22 | 86.36% |
| R_AMOUNT_POSITIVE | 18 | 4 | 22 | 81.82% |
| R_CURRENCY_ALLOWED | 19 | 3 | 22 | 86.36% |
| R_LEDGER_MATCH | 16 | 6 | 22 | 72.73% |
| R_CUSTOMER_REFERENCE | 17 | 2 | 19 | 89.47% |
| R_ORDER_KEY_UNIQUE | 18 | 4 | 22 | 81.82% |
| R_RECEIVED_WITHIN_SLA | 19 | 3 | 22 | 86.36% |

**By scope:**

| Window / Tenant | PASS / Eligible | FAIL findings | Distinct affected IDs | Hard failures |
| --- | --- | ---: | ---: | ---: |
| W1/A | 29/34 = 85.29% | 5 | 4 | 2 |
| W1/B | 35/42 = 83.33% | 7 | 6 | 3 |
| W2/A | 29/34 = 85.29% | 5 | 4 | 3 |
| W2/B | 33/41 = 80.49% | 8 | 6 | 2 |

W1 total **64/76 = 84.21%**; W2 total **62/75 = 82.67%**; entire fixture **126/151 ≈ 83.44%**. This is the **rule-observation pass share**; the **all-rules-clean SETTLED rate is 2/22 ≈ 9.09%**. Total of **25 findings across 20 unique affected IDs**.

**Coverage:** Source manifest expected 6 in every scope, observed 6, total 24. There are **28 expected rule×scope metric rows**, and **42 event×rule verdict rows per scope**. If E024 is lost from target, W2/B observed 5 vs expected 6 ⇒ BLOCK source gap. `COUNT(*)` after a LEFT JOIN must not replace `COUNT(target_key)`.

**Reference shadow:** When W2 reference evidence is lost, 9 W2 FK verdicts become UNKNOWN. FK totals **9 PASS, 1 FAIL, 9 UNKNOWN, 5 N/A**; observed **9/10 = 90.00%** while verified PASS share is **9/19 ≈ 47.37%**. Do not publish full quality from that observed rate.

**Policy:** `R_AMOUNT_POSITIVE` and `R_LEDGER_MATCH` are hard controls in the fixture; each scope has 2 or 3 verified hard finding occurrences ⇒ **all four BLOCK_PUBLISH**. Currency alert thresholds give W1 ⇒ REVIEW, W2 ⇒ WATCH, though failing records still require correction/quarantine.

**Java:** The independent verification program is expected to print `ALL_FIXTURE_ASSERTIONS_PASS` and preserve exact per-rule/per-scope counts; it does not replace PostgreSQL execution or business owner approval.

## Key Takeaways

**Measuring pass rates with SQL is the problem of defining the exact set being measured before writing the division.** `CASE`, `COUNT(*) FILTER`, `SUM`, `AVG`, and `GROUP BY` are only right after establishing **logical grain, source expected population, applicability/eligible, PASS/FAIL/UNKNOWN/N/A, rule version, and the source of truth**. `COUNT(boolean_expression)` does not count only TRUE; `NULL` introduces three-valued logic; `AVG` can drop UNKNOWN; `JOIN` can multiply records; and an unweighted average of percentages can diverge from the population rate. **A rule-observation PASS rate is not the clean-record rate, and a high score cannot replace a hard quality gate.** Always retain **numerator, denominator, evidence/coverage, distinct affected IDs, version, and publication authority** so SQL truly serves all six quality dimensions of **DATA_QUALITY**.

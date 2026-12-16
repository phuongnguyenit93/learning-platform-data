# Row Counts, Distinct Value Counts, and Missing Rates

## Learning Objectives

In **DATA_QUALITY**, *data profiling* gathers evidence to design quality controls—not merely running `COUNT(*)` or eyeballing random rows. Three foundational metric groups—**row counts, distinct counts, and missing rates**—look simple yet cause major distortion without clarity on **grain, scope, missingness definitions, denominators, and source completeness**.

The lesson **"Row Counts, Distinct Value Counts, and Missing Rates"** belongs to the **Data Profiling** chapter. After completion, learners will be able to:

1. Distinguish **physical rows**, **business records**, **unique identifiers**, **deliveries**, **valid records**, and **expected records**.
2. Use `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT column)`, `GROUP BY`, and `FILTER` accurately in PostgreSQL.
3. Define missingness across **NULL, empty strings, whitespace-only strings, placeholders/sentinels, and business conditional requiredness**.
4. Compute **missing count, nonmissing count, and missing rate** with consistent numerators/denominators; handle empty populations with **NO_POPULATION** instead of fabricating 0% or 100%.
5. Control distinct counts **before/after normalization**, by scope, by partition, and over time; distinguish **cardinality** from business-key uniqueness.
6. Use an **independent source manifest** to detect **record-level** missingness rather than confusing it with missing column values.
7. Compare **raw ingestion** with **source logical population** in the presence of retries, dropped records, unexpected records, or late-arriving data.
8. Build metric tables by **tenant/date/status** with counts, denominators, source versions, and traceable alert reasons.
9. Practice with SQL/PostgreSQL 14+ and Java 17 on the same fixture; verify benchmark figures independently.
10. Convert profiling findings into rules, quality gates, runbooks, and monitoring plans without exploding memory or metric label cardinality.

**Scope:** Self-contained material using simulated order pipeline data with no real PII. PostgreSQL 14+ creates `TEMP` tables within **a single session**. Java 17 uses only the standard library. Thresholds, currency units, statuses, and business rules are **hypothetical for learning** and require data-owner approval in production.

---

## 1. Three Questions Every Profiling Report Must Answer

### 1.1. "How Many Rows?" Depends on What a Row Means

Suppose the pipeline receives order `E05` twice due to a retry. If each delivery is stored as a physical row, `COUNT(*)` rises by **2** for E05, yet **order E05 remains one logical business record**. If an expected ID `E08` fails to arrive while an unexpected ID `E99` appears, **distinct delivered IDs** can still look complete even though source coverage is broken.

State explicitly:

| Counting unit | Grain | Example application |
| --- | --- | --- |
| **Physical row / delivery** | One payload write/receipt, including retries. | Measuring ingestion load, deduplication, and audit evidence. |
| **Logical record** | `(source,tenant,business_day,order_id)` or contract identity. | Counting true business orders. |
| **Expected source ID** | Manifest confirmed by source. | Measuring source-to-target coverage. |
| **Current canonical record** | One valid version representing each logical key. | Consumer accepted projection. |
| **Quarantine record** | Held logical record with reason/evidence. | Counting routed errors. |
| **Rule observation** | One record × one rule/version with applicability. | Measuring PASS/FAIL/UNKNOWN/N/A. |
| **Distinct customer ID** | Normalized customer identifier values. | Distribution, entropy/cardinality—not order count. |

**Never rename `row_count` to `customer_count`** when one customer can place multiple orders. Likewise, `COUNT(DISTINCT order_id)` does not guarantee key uniqueness if IDs are unique only **within a tenant** or reused over time.

### 1.2. "How Many Distinct Values?" Must State Comparison Rules

`NULL` differs from empty string `''`; three spaces `'   '` can differ from both. `'UNKNOWN'` may be a **valid value in one column** yet a **missing placeholder** in a customer ID column under a specific contract.

Before normalization:

~~~text
customer_id values:
'A01', 'A02', NULL, 'A02', '', 'A02'

COUNT(*)                      = 6
COUNT(customer_id)            = 5
COUNT(DISTINCT customer_id)   = 3    -- A01, A02, ''
MISSING with NULL/blank rule   = 2    -- NULL and ''
DISTINCT meaningful customers = 2    -- A01 and A02
~~~

`COUNT(DISTINCT customer_id)` **excludes NULL** yet **counts empty strings** if present. Know business semantics before treating raw distinct counts as meaningful diversity.

### 1.3. "What Is the Missing Rate?" Requires Choosing a Denominator

Formula for **missing rate of field `f` in population `P`**:

\[
\operatorname{MissingRate}(f,P)
=\frac{\#\{r\in P:\operatorname{isMissing}_f(r)\}}
{\#\{r\in P\}}\times100\%.
\]

Where:
- `P` is the **eligible record set** at the right grain/period/tenant/status.
- `isMissing_f` is the versioned **missingness definition for field f**.
- If `|P|=0`: outcome is **NO_POPULATION**; never divide by zero or default to 100% PASS.

Example: 7 missing customer IDs across **24 source orders** ⇒ **7/24≈29.17%**. If customer is required only on **20 SETTLED orders** and all 7 defects fall in SETTLED ⇒ **7/20=35.00%**. Same numerator, two denominators, **different business meanings**.

### 1.4. The Grain Belongs in the Metric Name

Recommended naming:

- `source_logical_row_count` and `raw_delivery_row_count` instead of an ambiguous `row_count`.
- `customer_missing_count_all_source` and `customer_required_missing_count_settled`.
- `customer_raw_distinct_count` and `customer_meaningful_distinct_count`.
- `source_manifest_expected_count` and `source_manifest_received_distinct_count`.
- `profiling_snapshot_id,run_id,tenant_id,business_date,field_name,rule_version` as *bounded-cardinality* metadata in report stores; never push every source ID into real-time metric labels.

A metric can be mathematically exact yet **meaningless or dangerous** when computed on the wrong population.

---

## 2. Counting Semantics in SQL

### 2.1. `COUNT(*)`, `COUNT(1)`, and `COUNT(column)`

In PostgreSQL:

~~~sql
-- Counts every row matching WHERE, including rows with NULL fields.
SELECT COUNT(*) AS all_rows
FROM orders;

-- With a non-NULL literal like 1, also counts every row.
SELECT COUNT(1) AS all_rows_too
FROM orders;

-- Counts only rows where customer_id IS NOT NULL.
SELECT COUNT(customer_id) AS non_null_customer_cells
FROM orders;
~~~

`COUNT(*)` and `COUNT(1)` share identical semantics here; never assume `COUNT(1)` is always faster. `COUNT(customer_id)` counts `''`, `'   '`, and `'UNKNOWN'` because they are **not SQL NULL**.

Useful identity:

\[
N_{\mathrm{NULL}}(f)=\operatorname{COUNT(*)}-\operatorname{COUNT}(f).
\]

Yet that gives the **NULL count**, not necessarily the business **missing count**.

### 2.2. `COUNT(DISTINCT column)` Counts Distinct Values, Not Unique Records

~~~sql
SELECT
    COUNT(*) AS n_rows,
    COUNT(customer_id) AS nonnull_customer,
    COUNT(DISTINCT customer_id) AS raw_distinct_customers
FROM orders;
~~~

In PostgreSQL, `COUNT(DISTINCT customer_id)` ignores NULLs. That differs from `SELECT DISTINCT customer_id FROM orders`, which returns **one NULL row** as a distinct group. Neither proves each customer has only one order.

To count **composite key groups**, include the full key and guard null semantics:

~~~sql
SELECT COUNT(*) AS business_key_groups
FROM (
    SELECT tenant_id,business_date,order_id
    FROM orders
    GROUP BY tenant_id,business_date,order_id
) groups;
~~~

For nullable business IDs, add mandatory key rules and separate NULL handling; a NULL group here **does not** prove a valid identity.

### 2.3. Missing Rates with `FILTER` and `NULLIF`

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS customer_nulls,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id)=''
    ) AS customer_null_or_blank,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id)=''
        )/NULLIF(COUNT(*),0),
        2
    ) AS missing_pct
FROM orders;
~~~

`NULLIF(COUNT(*),0)` prevents division by zero when `WHERE` matches zero rows. On an empty population, the rate becomes `NULL`—render it as **NO_POPULATION** or an equivalent reason rather than silently substituting 0%.

### 2.4. NULL, Empty, Whitespace, Placeholder, and Invalid Differ

| customer_id value | `COUNT(customer_id)` | Missing under `NULL/blank/UNKNOWN` | Reason |
| --- | --- | --- | --- |
| `NULL` | No | **Yes** | Not provided by source. |
| `''` | Yes | **Yes** | Empty string. |
| `'   '` | Yes | **Yes** | ASCII whitespace only. |
| `'UNKNOWN'` | Yes | **Yes in fixture** | Contract-designated placeholder. |
| `'A01'` | Yes | No | Meaningful ID. |
| `'unknown'` | Yes | **Yes after UPPER/TRIM** | Normalized per contract. |
| `'0'` | Yes | **Contract-dependent**, not automatic | Could be a real business ID. |

Never apply an `"UNKNOWN"` blacklist mechanically to every column: in a ticket-status column, `UNKNOWN` may be a genuine status; in this lesson's `customer_id` column it is defined as missing.

PostgreSQL `BTRIM` trims common spaces by default, **not every Unicode whitespace character**; Java `String.strip()`/`isBlank()` also differs from `trim()` on certain characters. In multilingual/Unicode environments, version normalization and write cross-runtime SQL–Java golden tests.

### 2.5. Missing Is Not the Same as Invalid

- `amount_vnd IS NULL`: **missing**.
- `amount_vnd=0`: **present**, yet if SETTLED orders must be positive, **validity FAIL**.
- `amount_vnd=-50000`: **present**, **validity FAIL**.
- `contact_email='not-an-email'`: **not missing**, **format validity FAIL**.
- `customer_id='A01'`: **not missing**, yet still FK-invalid if parent does not exist.
- A record **never delivered to the pipeline**: **population coverage gap**, invisible to `IS NULL` on arrived rows.

---

## 3. Designing a Reproducible Fixture

The lesson uses **24 logical orders E01–E24** across **two days** (2026-12-09 and 2026-12-10) and **two tenants A/B**, with six logical orders per `(business_date,tenant_id)`. Each scope has **5 SETTLED and 1 CANCELLED**. Edge cases include missing fields, bad formats, valid repeats, retries, source gaps, and an unexpected ID.

### 3.1. Source Manifest

| Business date | Tenant | Expected logical IDs | Expected source rows |
| --- | --- | --- | ---: |
| **2026-12-09** | A | E01–E06 | **6** |
| **2026-12-09** | B | E07–E12 | **6** |
| **2026-12-10** | A | E13–E18 | **6** |
| **2026-12-10** | B | E19–E24 | **6** |
| **Total** | | **24 source IDs** | **24** |

`E06, E12, E18, E24` are CANCELLED. Profiling metrics inspect **all source rows** including CANCELLED, while certain **required-field rules** apply only to SETTLED.

### 3.2. Intentional Edge Cases in Customer and Email

**Customer ID:**

- SQL NULL: **E03, E14, E22** — **3 rows**.
- Empty string: **E05, E19** — **2 rows**.
- Whitespace-only: **E09** — **1 row**.
- Sentinel `UNKNOWN`: **E17** — **1 row**.
- Remaining meaningful customers are **A01, A02, B01, B02**.

Thus **7/24≈29.17%** of source customer IDs are missing per contract; there are **4 meaningful distinct customers** source-wide. Yet raw SQL gives `COUNT(customer_id)=21` and `COUNT(DISTINCT customer_id)=7` before normalization.

**Email:**

- NULL: **E02, E08, E16, E23** — **4 rows**.
- Empty/whitespace: **E06, E20** — **2 rows**.
- Present but malformed: **E11 = not-an-email** — **1 row**.

Thus **6/24=25.00%** of emails are missing, plus **1 non-missing malformed email**. Do not add invalid emails to missing counts unless the business contract defines invalid as missing.

### 3.3. Amount Defects Differ from Missingness

- `amount_vnd IS NULL` on **E04, E17** ⇒ **2/24≈8.33%** missing.
- E10 has `amount_vnd=0` ⇒ **present yet non-positive**.
- E21 has `amount_vnd=-50000` ⇒ **present yet non-positive**.
- Other orders have amounts `n×100000` for `n=1..24`.
- `SUM(amount_vnd)=24,750,000 VND` across the 24 source rows. SQL `SUM` ignores NULL; this total **does not represent accepted revenue** because it includes CANCELLED orders and invalid amounts.

Amounts here are labeled in synthetic VND with no FX conversion. Production systems must group by currency/unit and verify normalized-amount authority.

### 3.4. Raw Deliveries Intentionally Differ from Logical Source

The pipeline receives:
- **Missing E08 and E22** relative to the source manifest.
- **E05 and E14 delivered twice** (two physical retry rows).
- **Unexpected E99 outside the manifest** in tenant B on Dec 10, amount **990,000 VND**.

Hence:

\[
N_{\text{raw}}=24-2+2+1=\boxed{25}.
\]

Raw has **25 physical rows** and **23 distinct delivered IDs**; only **22/24 expected source IDs** arrived. Two duplicate deliveries and one extra ID cannot "compensate" for two lost source IDs.

**Raw physical total amount** is **24,640,000 VND**, deceptively close to **24,750,000 VND** despite broken ID sets. This shows why "close" counts or sums never replace exact manifest reconciliation.

### 3.5. Initial Golden Summary

| Metric | Authoritative source | Raw deliveries |
| --- | ---: | ---: |
| Physical rows | **24** | **25** |
| Distinct order IDs | **24** | **23** (includes E99) |
| Expected IDs received | **24/24** (source itself) | **22/24** |
| Source-missing IDs | 0 | **E08, E22** |
| Unexpected IDs | 0 | **E99** |
| Physical duplicate groups | 0 | **E05, E14** |
| Customer missing per contract | **7** | **8** |
| Customer missing share | **29.17%** | **32.00%** |
| Email missing | **6** | **5** |
| Amount missing | **2** | **2** |
| Amount sum (illustrative VND) | **24,750,000** | **24,640,000** |

Never cite raw 32% to claim "source customer missingness worsened to 32%": the source still has **7/24**, whereas raw dropped one customer-missing ID (E22), received two retries of customer-missing E05/E14, and gained E99 (which has a customer). **They are two different populations.**

---

## 4. PostgreSQL: Building Source and Delivery Tables

### 4.1. Initialize Source Snapshot with Explicit Logical Key

Run all SQL in **one experimental PostgreSQL 14+ session**. Each `CREATE TEMP` runs once per session; open a new session to restart cleanly. Never create or alter real business tables.

~~~sql
CREATE TEMP TABLE dq_source_orders (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    business_status text NOT NULL
        CHECK (business_status IN ('SETTLED','CANCELLED')),
    customer_id text,
    contact_email text,
    amount_vnd numeric(16,0),
    PRIMARY KEY (
        source_snapshot_id,business_date,tenant_id,order_id
    )
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS order_id,
        CASE WHEN n<=12 THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS business_date,
        CASE WHEN n BETWEEN 1 AND 6
               OR n BETWEEN 13 AND 18
            THEN 'A'
            ELSE 'B'
        END AS tenant_id
    FROM GENERATE_SERIES(1,24) AS g(n)
)
INSERT INTO dq_source_orders (
    source_snapshot_id,business_date,tenant_id,order_id,
    business_status,customer_id,contact_email,amount_vnd
)
SELECT
    'SRC-PROFILE-v1',
    business_date,tenant_id,order_id,
    CASE WHEN n IN (6,12,18,24)
        THEN 'CANCELLED'
        ELSE 'SETTLED'
    END,
    CASE
        WHEN n IN (3,14,22) THEN NULL::text
        WHEN n IN (5,19) THEN ''
        WHEN n=9 THEN '   '
        WHEN n=17 THEN 'UNKNOWN'
        WHEN tenant_id='A' THEN
            CASE WHEN n%2=0 THEN 'A02' ELSE 'A01' END
        ELSE
            CASE WHEN n%2=0 THEN 'B02' ELSE 'B01' END
    END,
    CASE
        WHEN n IN (2,8,16,23) THEN NULL::text
        WHEN n=6 THEN ''
        WHEN n=20 THEN '   '
        WHEN n=11 THEN 'not-an-email'
        ELSE 'user'||n::text||'@example.test'
    END,
    CASE
        WHEN n IN (4,17) THEN NULL::numeric
        WHEN n=10 THEN 0::numeric
        WHEN n=21 THEN -50000::numeric
        ELSE (n*100000)::numeric
    END
FROM numbered;

SELECT COUNT(*) AS source_rows
FROM dq_source_orders;
~~~

Expected: **24 source rows**; the primary key enforces one logical order per snapshot/date/tenant. Having a PK at the source **does not prove** raw deliveries are complete or duplicate-free.

### 4.2. Authoritative Source Manifest

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    expected_order_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (
        source_snapshot_id,business_date,tenant_id
    ),
    CHECK (
        expected_count=CARDINALITY(expected_order_ids)
    )
);

INSERT INTO dq_source_manifest VALUES
    (
        'SRC-PROFILE-v1',DATE '2026-12-09','A',
        ARRAY['E01','E02','E03','E04','E05','E06'],
        6,TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-09','B',
        ARRAY['E07','E08','E09','E10','E11','E12'],
        6,TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-10','A',
        ARRAY['E13','E14','E15','E16','E17','E18'],
        6,TIMESTAMPTZ '2026-12-10 10:00:00+07'
    ),
    (
        'SRC-PROFILE-v1',DATE '2026-12-10','B',
        ARRAY['E19','E20','E21','E22','E23','E24'],
        6,TIMESTAMPTZ '2026-12-10 10:00:00+07'
    );
~~~

A manifest is an **independent input** declared by the authoritative source—never `SELECT DISTINCT` from the target table disguised as expected. Real systems add source offsets/checksums, source identity, finality, partition version, time zone, and signing authority. ID arrays fit small exercises; never store one giant array for hundreds of millions of IDs.

### 4.3. Create Raw Deliveries with Retries and Source Gaps

~~~sql
CREATE TEMP TABLE dq_raw_deliveries (
    delivery_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    business_status text NOT NULL,
    customer_id text,
    contact_email text,
    amount_vnd numeric(16,0)
);

-- Deliver everything except E08 and E22.
INSERT INTO dq_raw_deliveries
SELECT
    'raw-'||s.order_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
WHERE s.order_id NOT IN ('E08','E22');

-- Retry E05 and E14: adds physical deliveries,
-- WITHOUT creating new business orders.
INSERT INTO dq_raw_deliveries
SELECT
    'retry-'||s.order_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
WHERE s.order_id IN ('E05','E14');

-- One delivery ID outside the manifest/source.
INSERT INTO dq_raw_deliveries VALUES (
    'raw-E99','SRC-PROFILE-v1',
    DATE '2026-12-10','B',
    'E99','SETTLED','B01','user99@example.test',990000
);

SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT order_id) AS delivered_distinct_ids,
    SUM(amount_vnd) AS physical_amount_vnd
FROM dq_raw_deliveries;
~~~

Expected: **25 physical deliveries**, **23 distinct order IDs**, and **24,640,000 VND** across raw physical rows. This is **neither** revenue nor a reconciled business total because retries are double-counted, E99 is extra, and two source IDs are missing.

### 4.4. Reconcile Source and Raw Independently Up Front

~~~sql
SELECT
    business_date,tenant_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM dq_raw_deliveries
GROUP BY business_date,tenant_id
ORDER BY business_date,tenant_id;
~~~

| Date | Tenant | Raw physical | Raw distinct | Expected source |
| --- | --- | ---: | ---: | ---: |
| Dec 09 | A | **7** | **6** | 6 |
| Dec 09 | B | **5** | **5** | 6 |
| Dec 10 | A | **7** | **6** | 6 |
| Dec 10 | B | **6** | **6** (includes E99) | 6 |
| **Total** | | **25** | **23** | **24** |

**Warning:** W2/B has raw distinct **6**, matching expected count **6**, yet is still **missing E22** and carries **E99**. This illustrates **compensating differences**: simple count checks fail to catch source mismatches accurately.

---

## 5. Proper Normalization to Measure Missingness and Distinct Counts

### 5.1. Same Normalization Policy for Source and Raw

To compare "source missingness" fairly against "missingness in arrived deliveries," standardize missingness first. We use a combined view while keeping `population` explicit so **denominators never mix**:

~~~sql
CREATE TEMP VIEW dq_profile_input AS
SELECT
    'SOURCE'::text AS population,
    NULL::text AS delivery_id,
    s.source_snapshot_id,s.business_date,
    s.tenant_id,s.order_id,s.business_status,
    s.customer_id,s.contact_email,s.amount_vnd
FROM dq_source_orders s
UNION ALL
SELECT
    'RAW_DELIVERY',
    d.delivery_id,
    d.source_snapshot_id,d.business_date,
    d.tenant_id,d.order_id,d.business_status,
    d.customer_id,d.contact_email,d.amount_vnd
FROM dq_raw_deliveries d;

CREATE TEMP VIEW dq_profile_normalized AS
SELECT
    p.*,
    CASE
        WHEN p.customer_id IS NULL
          OR BTRIM(p.customer_id)=''
          OR UPPER(BTRIM(p.customer_id))='UNKNOWN'
            THEN NULL::text
        ELSE UPPER(BTRIM(p.customer_id))
    END AS customer_clean,
    CASE
        WHEN p.contact_email IS NULL
          OR BTRIM(p.contact_email)=''
            THEN NULL::text
        ELSE LOWER(BTRIM(p.contact_email))
    END AS email_clean,
    (
        p.customer_id IS NULL
        OR BTRIM(p.customer_id)=''
        OR UPPER(BTRIM(p.customer_id))='UNKNOWN'
    ) AS customer_is_missing,
    (
        p.contact_email IS NULL
        OR BTRIM(p.contact_email)=''
    ) AS email_is_missing,
    (p.amount_vnd IS NULL) AS amount_is_missing
FROM dq_profile_input p;
~~~

Booleans `customer_is_missing`, `email_is_missing`, and `amount_is_missing` are **profiling-derived flags**; they do not automatically assign `FAIL` where fields are optional by status. Source tables stay immutable during the lab.

### 5.2. Inspect Normalized Values of Failing Rows

~~~sql
SELECT
    population,order_id,
    customer_id,customer_clean,customer_is_missing,
    contact_email,email_clean,email_is_missing,
    amount_vnd,amount_is_missing
FROM dq_profile_normalized
WHERE population='SOURCE'
  AND (
        customer_is_missing
     OR email_is_missing
     OR amount_is_missing
  )
ORDER BY order_id;
~~~

Source missing-customer IDs are **E03, E05, E09, E14, E17, E19, E22**. Missing-email IDs are **E02, E06, E08, E16, E20, E23**; missing-amount IDs are **E04, E17**. E17 falls in two groups (customer placeholder and NULL amount), so never sum missing-field counts and call it **distinct affected records**.

### 5.3. Distinguish Raw Distinct from Meaningful Distinct

~~~sql
SELECT
    population,
    COUNT(*) AS physical_rows,
    COUNT(customer_id) AS customer_non_null_cells,
    COUNT(DISTINCT customer_id)
        AS customer_raw_distinct,
    COUNT(customer_clean)
        AS customer_meaningful_cells,
    COUNT(DISTINCT customer_clean)
        AS customer_meaningful_distinct,
    COUNT(DISTINCT order_id)
        AS distinct_order_ids
FROM dq_profile_normalized
GROUP BY population
ORDER BY population;
~~~

Expected for **SOURCE**:
- `physical_rows=24`.
- `customer_non_null_cells=21`.
- `customer_raw_distinct=7` covering `A01,A02,B01,B02,'','   ','UNKNOWN'`.
- `customer_meaningful_cells=17` = 24−7.
- `customer_meaningful_distinct=4`.
- `distinct_order_ids=24`.

For **RAW_DELIVERY**, `customer_meaningful_distinct` remains **4** while other metrics shift. **Distinct=4 neither proves raw is complete** nor implies low missingness: 4 customer IDs can repeat across millions of orders.

### 5.4. Why Normalize Yet Preserve Raw Values

Never `UPDATE` raw data to replace blanks with NULLs before saving evidence. Keep:
- `raw_value` to investigate producer/ingestion bugs.
- `normalized_value` and `normalization_version` for reproducible metrics.
- `missing_reason`: `SQL_NULL`, `EMPTY`, `WHITESPACE`, `SENTINEL` as required.
- `rule_applicability` and `source_snapshot_id` to know when completeness is actually violated.
- Source lineage/ACL; omit sensitive values from metric labels.

If `TRIM/UPPER` is applied without recording a version, two periods may show **different cardinalities solely from code changes** rather than source changes.

---

## 6. Computing Row Counts, Distincts, and Missing Rates Source-Wide

### 6.1. Standard Summary Query with Numerators and Denominators

~~~sql
SELECT
    population,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(customer_id) AS customer_nonnull_sql,
    COUNT(DISTINCT customer_id)
        AS customer_raw_distinct,
    COUNT(DISTINCT customer_clean)
        AS meaningful_customer_distinct,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS email_missing,
    COUNT(*) FILTER (
        WHERE amount_is_missing
    ) AS amount_missing,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS customer_missing_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE email_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS email_missing_pct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE amount_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS amount_missing_pct
FROM dq_profile_normalized
GROUP BY population
ORDER BY population;
~~~

Expected:

| Metric | SOURCE | RAW_DELIVERY |
| --- | ---: | ---: |
| `COUNT(*)` | **24** | **25** |
| `COUNT(DISTINCT order_id)` | **24** | **23** |
| SQL non-NULL customer cells | **21** | **22** |
| Raw distinct customer values | **7** | **7** |
| Meaningful distinct customers | **4** | **4** |
| Customer missing count | **7** | **8** |
| Customer missing rate | **29.17%** | **32.00%** |
| Email missing count | **6** | **5** |
| Email missing rate | **25.00%** | **20.00%** |
| Amount missing count | **2** | **2** |
| Amount missing rate | **8.33%** | **8.00%** |

**Disallowed conclusion:** "Email quality improved 25%→20%" when switching **population** from canonical source to raw deliveries rather than comparing the same cohort over time. E08 had a NULL email yet was dropped in raw, making raw metrics look **artificially better**.

### 6.2. Count NULL, Blank, and Placeholder Separately

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS sql_null,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_or_whitespace,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
          AND UPPER(BTRIM(customer_id))='UNKNOWN'
    ) AS unknown_sentinel,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
          AND UPPER(BTRIM(customer_id))<>'UNKNOWN'
    ) AS meaningful_present
FROM dq_source_orders;
~~~

Expected: **24 = 3 NULL + 3 blank/whitespace + 1 sentinel + 17 meaningful**. Buckets must be **mutually exclusive**; counting the same record as both NULL and blank makes totals exceed the population.

### 6.3. Format Validity Is Not Missingness

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
    ) AS email_present,
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
          AND email_clean !~*
              '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
    ) AS present_but_bad_format,
    COUNT(*) FILTER (
        WHERE NOT email_is_missing
          AND email_clean ~*
              '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
    ) AS present_and_format_ok
FROM dq_profile_normalized
WHERE population='SOURCE';
~~~

Expected: **18 present emails**, **1 present-but-bad-format (E11)**, and **17 present-and-format-ok**. This regex is a **limited technical illustration**, not a full RFC email validator or proof that the mailbox actually exists.

### 6.4. Distinguish Missing Amount from Non-Positive Amount

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_vnd=0
    ) AS amount_zero_present,
    COUNT(*) FILTER (
        WHERE amount_vnd<0
    ) AS amount_negative_present,
    COUNT(amount_vnd) AS amount_nonnull,
    SUM(amount_vnd) AS raw_amount_sum_vnd
FROM dq_source_orders;
~~~

Expected: **2 missing** (E04, E17), **1 zero** (E10), **1 negative** (E21), **22 non-NULL amount cells**, raw sum **24,750,000 VND**. Under a contract requiring SETTLED amounts to be positive, E10/E21 are **validity FAILs**, not missing.

---

## 7. Profiling by Date, Tenant, and Business Status

### 7.1. Never Report Only Global Averages

A source-wide rate can hide defects isolated to a specific tenant. Keep **numerators and denominators per scope**:

~~~sql
SELECT
    population,business_date,tenant_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_rows,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS cancelled_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS missing_email,
    COUNT(*) FILTER (
        WHERE amount_is_missing
    ) AS missing_amount,
    COUNT(DISTINCT customer_clean)
        AS meaningful_customer_distinct,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_customer_pct
FROM dq_profile_normalized
GROUP BY population,business_date,tenant_id
ORDER BY population,business_date,tenant_id;
~~~

**Authoritative source (each scope has 6 rows):**

| Date | Tenant | SETTLED / CANCELLED | Customer missing | Email missing | Amount missing | Customer missing % | Clean distinct customers |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Dec 09 | A | 5 / 1 | **2** | **2** | **1** | **33.33%** | 2 |
| Dec 09 | B | 5 / 1 | **1** | **1** | **0** | **16.67%** | 2 |
| Dec 10 | A | 5 / 1 | **2** | **1** | **1** | **33.33%** | 2 |
| Dec 10 | B | 5 / 1 | **2** | **2** | **0** | **33.33%** | 2 |
| **Total** | | **20 / 4** | **7** | **6** | **2** | **29.17%** | **4 source-wide** |

Each scope has **2 distinct meaningful customers**, yet the source-wide total is **4**, not `2+2+2+2=8`, because A01/A02 repeat across both days and B01/B02 do as well. **Distinct count is not additive across partitions** whenever value sets overlap.

**Raw delivered populations** have different denominators:

| Date | Tenant | Raw physical | Customer missing | Missing % | Email missing |
| --- | --- | ---: | ---: | ---: | ---: |
| Dec 09 | A | **7** | **3** | **42.86%** | 2 |
| Dec 09 | B | **5** | **1** | **20.00%** | 0 |
| Dec 10 | A | **7** | **3** | **42.86%** | 1 |
| Dec 10 | B | **6** | **1** | **16.67%** | 2 |
| **Total** | | **25** | **8** | **32.00%** | 5 |

These rates describe **raw deliveries** only—never call them source logical population quality. On Dec 10, tenant B received **E99 (with customer)** instead of **E22 (missing customer)**, making raw missingness look artificially lower.

### 7.2. Daily Breakdown: Fluctuation or Population Shift?

~~~sql
SELECT
    business_date,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_customer,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_customer_pct,
    COUNT(*) FILTER (
        WHERE email_is_missing
    ) AS missing_email
FROM dq_profile_normalized
WHERE population='SOURCE'
GROUP BY business_date
ORDER BY business_date;
~~~

Expected:

- **Dec 09:** 12 source rows, 3 missing customer, **25.00%**; 3 missing email.
- **Dec 10:** 12 source rows, 4 missing customer, **33.33%**; 3 missing email.
- Missing customer rate rose by **8.33 percentage points**, not "8.33% relative." Relative to 25%, the increase is roughly **33.33%**.
- Even though both days have 12 rows and a 6 A / 6 B tenant mix, two days in a fixture are **insufficient** to conclude a long-term trend or root cause.

Delta calculations must document metric version, denominator, and source finality. In production, a day with half its batches cannot be compared directly against a finalized day.

### 7.3. Status-Conditional Requiredness: Never Fold N/A into FAIL

Suppose rule **CUSTOMER_REQUIRED_FOR_SETTLED** requires customer only when `business_status='SETTLED'`:

~~~sql
SELECT
    population,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS eligible_settled,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND customer_is_missing
    ) AS required_missing,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS not_applicable_cancelled,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND customer_is_missing
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE business_status='SETTLED'
            ),0
        ),2
    ) AS required_customer_missing_pct
FROM dq_profile_normalized
WHERE population='SOURCE'
GROUP BY population;
~~~

Expected: **20 eligible SETTLED**, **7 required missing**, **4 CANCELLED N/A**, violation rate **35.00%**. This is the **rule failure rate** for a required field, distinct from the **29.17% profiling missing rate across all 24 source rows**. In the fixture, no CANCELLED order happens to miss customer, so the numerators match; that is a **coincidence of sample data**, not a rule.

### 7.4. Missingness Across Multiple Columns Does Not Sum to "Affected Orders"

A single source order can miss multiple fields. E17 has both `UNKNOWN` customer **and** NULL amount. To count distinct orders with **at least one** missing field:

~~~sql
SELECT
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE customer_is_missing
           OR email_is_missing
           OR amount_is_missing
    ) AS rows_with_any_missing,
    COUNT(*) FILTER (
        WHERE (
            customer_is_missing::integer
          + email_is_missing::integer
          + amount_is_missing::integer
        )>=2
    ) AS rows_with_two_or_more_missing,
    SUM(
        customer_is_missing::integer
      + email_is_missing::integer
      + amount_is_missing::integer
    ) AS missing_cells
FROM dq_profile_normalized
WHERE population='SOURCE';
~~~

**Expected**:
- Missing customer **7 cells**, email **6 cells**, amount **2 cells** ⇒ **15 missing cells** total.
- E17 has two missing fields ⇒ **14 distinct source orders have at least one missing field**; **1 order has two or more missing fields**.
- Note: casting Boolean to integer is PostgreSQL syntax; the view predicates always return TRUE/FALSE because they handle `IS NULL`, so no UNKNOWN arises in the sum.

The rate **14/24≈58.33% of records have at least one missing field** does not equal the 29.17% customer missing rate or 15 missing cells. Those are three distinct denominators/observation units.

### 7.5. Distinctness Ratio Needs Context

An exploratory metric—**not a default quality score**—can be defined as:

\[
\operatorname{DistinctnessRatio}(f,P)=
\frac{\#\text{distinct meaningful values}}
{\#\text{nonmissing eligible field observations}}.
\]

For source-wide customer ID: **4/17≈23.53%**. A low ratio **does not** prove customer duplication: one customer may legitimately place multiple orders. For `order_id` when the contract requires uniqueness within a namespace, distinctness ratio can serve as a warning **yet cannot replace exact duplicate-group checks**.

**Never assume "higher is better" for every column:** low-distinct `country_code` can be completely normal, while a UUID column with near-100% distinctness can still hide duplicated real-world orders assigned fresh UUIDs.

---

## 8. Computing Accurately on Empty or Incomplete Populations

### 8.1. Zero Rows Differs from Zero Missing

~~~sql
-- Empty set: COUNT=0, yet rate must be NULL.
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE customer_is_missing
    ) AS missing_count,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_is_missing
        )/NULLIF(COUNT(*),0),2
    ) AS missing_pct
FROM dq_profile_normalized
WHERE population='SOURCE'
  AND tenant_id='TENANT_NOT_IN_FIXTURE';
~~~

Returns `row_count=0`, `missing_count=0`, `missing_pct=NULL`. Never interpret `missing_count=0` as **100% complete** when the **source sent zero records** or an entire partition failed to load.

### 8.2. Quantitative Metadata of a Report

A `quality_metric` record should include:

- `population_state`: `FINAL` / `PROVISIONAL` / `INCOMPLETE_SOURCE` / `EMPTY_EXPECTED` / `NOT_EVALUATED`.
- `source_snapshot_id`, `source_manifest_id`, and `as_of`.
- `logical_grain`, `population_filter`, `field/rule_version`.
- `expected_rows`, `observed_rows`, `missing_count`, `nonmissing_count`, and `distinct_count`.
- Nullable `missing_pct` with `pct_status` carrying reason `NO_POPULATION`.
- `quality_gate`: PASS/WARN/BLOCK/HOLD based on expected coverage and business thresholds.
- `readback_hash`/result revision if audit requires it; never replace exact equality checks with hashes where strict proof is required.

Persist **raw numerators and denominators**, not only rounded percentages, so metrics remain properly aggregatable.

### 8.3. Compare Only Finalized Periods Under Matching Definitions

An incremental pipeline might receive 10/24 source IDs before 10:00 and all 24 afterward. A missing rate computed on the **10 arrived rows** might look artificially low if field-incomplete orders simply haven't arrived yet. That proves nothing about source quality. Record:
- Is the source manifest finalized? How many partitions/source IDs are still missing?
- What snapshot/cutoff applies? Are there late arrivals or retractions?
- Is the denominator logical or physical? Has deduplication run?
- Did normalization or rule versions change?
- Compute real trends only when state and policy align across both periods.

---

## 9. Reconciling Expected Source Counts Against Received Counts

### 9.1. Source Manifest vs. Source Snapshot: Exact Key-Set Comparison

~~~sql
WITH expected AS (
    SELECT
        m.source_snapshot_id,m.business_date,
        m.tenant_id,x.order_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_order_ids) AS x(order_id)
),
source_keys AS (
    SELECT
        source_snapshot_id,business_date,
        tenant_id,order_id
    FROM dq_source_orders
)
SELECT 'SOURCE_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM source_keys
) missing
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM (
    SELECT * FROM source_keys
    EXCEPT SELECT * FROM expected
) unexpected;
~~~

Expected **0 rows**: source table S1 holds exact authoritative IDs. Never substitute `COUNT(source)=COUNT(expected)` for exact sets; two swapped IDs preserve equal counts while remaining wrong.

### 9.2. Reconciling Raw: Catching Missing E08/E22 and Extra E99

~~~sql
CREATE TEMP VIEW dq_expected_keys AS
SELECT
    m.source_snapshot_id,m.business_date,
    m.tenant_id,x.order_id
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_order_ids) AS x(order_id);

CREATE TEMP VIEW dq_delivered_keys AS
SELECT DISTINCT
    source_snapshot_id,business_date,
    tenant_id,order_id
FROM dq_raw_deliveries;

WITH missing AS (
    SELECT * FROM dq_expected_keys
    EXCEPT SELECT * FROM dq_delivered_keys
),
unexpected AS (
    SELECT * FROM dq_delivered_keys
    EXCEPT SELECT * FROM dq_expected_keys
)
SELECT 'MISSING_EXPECTED' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_RAW',* FROM unexpected
ORDER BY issue,business_date,tenant_id,order_id;
~~~

Expected:
- `MISSING_EXPECTED`: **2026-12-09/B/E08**, **2026-12-10/B/E22**.
- `UNEXPECTED_RAW`: **2026-12-10/B/E99**.

**Raw has 23 distinct delivered IDs yet only 22 expected IDs arrived**; raw contains extra E99. Even when a group's distinct count equals expected count, exact set checks remain essential.

### 9.3. Detecting Two Duplicate Physical Deliveries

~~~sql
SELECT
    source_snapshot_id,business_date,tenant_id,order_id,
    COUNT(*) AS deliveries,
    ARRAY_AGG(delivery_id ORDER BY delivery_id) AS IDs
FROM dq_raw_deliveries
GROUP BY
    source_snapshot_id,business_date,tenant_id,order_id
HAVING COUNT(*)>1
ORDER BY business_date,tenant_id,order_id;
~~~

Expected: **two groups**, **E05** and **E14**, each with two deliveries. The raw PK is `delivery_id`, so both deliveries for the same `order_id` are stored cleanly for audit without multiplying business records in the current projection.

### 9.4. Expected / Received / Physical Table by Scope

~~~sql
WITH expected AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,
        COUNT(*) AS expected_rows
    FROM dq_expected_keys
    GROUP BY source_snapshot_id,business_date,tenant_id
),
received AS (
    SELECT
        e.source_snapshot_id,e.business_date,e.tenant_id,
        COUNT(*) AS received_expected_rows
    FROM dq_expected_keys e
    JOIN dq_delivered_keys d
      ON d.source_snapshot_id=e.source_snapshot_id
     AND d.business_date=e.business_date
     AND d.tenant_id=e.tenant_id
     AND d.order_id=e.order_id
    GROUP BY
        e.source_snapshot_id,e.business_date,e.tenant_id
),
raw AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,
        COUNT(*) AS physical_deliveries,
        COUNT(DISTINCT order_id) AS raw_distinct_orders
    FROM dq_raw_deliveries
    GROUP BY
        source_snapshot_id,business_date,tenant_id
)
SELECT
    e.business_date,e.tenant_id,
    e.expected_rows,
    COALESCE(r.received_expected_rows,0)
        AS received_expected_rows,
    e.expected_rows
      -COALESCE(r.received_expected_rows,0)
        AS missing_source_rows,
    COALESCE(raw.physical_deliveries,0)
        AS raw_physical_deliveries,
    COALESCE(raw.raw_distinct_orders,0)
        AS raw_distinct_orders,
    ROUND(
        100.0*COALESCE(r.received_expected_rows,0)
        /NULLIF(e.expected_rows,0),2
    ) AS source_coverage_pct
FROM expected e
LEFT JOIN received r
  ON r.source_snapshot_id=e.source_snapshot_id
 AND r.business_date=e.business_date
 AND r.tenant_id=e.tenant_id
LEFT JOIN raw
  ON raw.source_snapshot_id=e.source_snapshot_id
 AND raw.business_date=e.business_date
 AND raw.tenant_id=e.tenant_id
ORDER BY e.business_date,e.tenant_id;
~~~

| Scope | Expected | Received expected | Missing | Raw physical | Raw distinct | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 09 A | 6 | **6** | 0 | 7 | 6 | **100%** |
| Dec 09 B | 6 | **5** | **1** | 5 | 5 | **83.33%** |
| Dec 10 A | 6 | **6** | 0 | 7 | 6 | **100%** |
| Dec 10 B | 6 | **5** | **1** | 6 | 6 | **83.33%** |
| **Total** | **24** | **22** | **2** | **25** | **23** | **91.67%** |

**Do not confuse `coverage=22/24` with `completeness=17/24`.** Coverage asks **whether expected rows arrived**; completeness asks **whether customer values in selected rows are missing**. Both are needed, with distinct grains and denominators.

### 9.5. Manifests Can Be Wrong Too: Check Uniqueness and Finality

~~~sql
-- Disallow duplicate expected IDs within the same scope.
SELECT
    m.source_snapshot_id,m.business_date,
    m.tenant_id,x.order_id,COUNT(*) AS occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_order_ids) AS x(order_id)
GROUP BY
    m.source_snapshot_id,m.business_date,m.tenant_id,
    x.order_id
HAVING COUNT(*)>1;

-- Illustrative as-of check after all manifests finalize.
SELECT
    source_snapshot_id,business_date,tenant_id,
    finalized_at
FROM dq_source_manifest
WHERE finalized_at >
    TIMESTAMPTZ '2026-12-10 12:00:00+07';
~~~

Both queries expect **0 rows**. In real systems, verify manifest signatures, versions, offsets, or appropriate immutable evidence rather than trusting finality from a self-reported timestamp alone. `CARDINALITY(expected_order_ids)=expected_count` does not prove IDs are unique.

### 9.6. Why a Single Aggregate Number Is Inconclusive

In W2/B, `expected_rows=6` and `raw_distinct_orders=6`, yet **E22 is missing and E99 is extra**. Source-wide raw amount `24,640,000` and source amount `24,750,000 VND` differ by only `110,000 VND` despite wrong IDs, retries, and missing amounts. Another dataset could easily make totals **match identically** while IDs differ via offsetting errors. **Aggregate metrics are signals; exact key/content reconciliation is the proof that closes a gate.**

---

## 10. Turning Profiling Metrics into Rules and Quality Gates

### 10.1. No Single Threshold Fits Every Field

| Rule or signal | Population / denominator | Illustrative policy | Fixture result |
| --- | --- | --- | --- |
| `SOURCE_MANIFEST_COVERAGE` | 24 exact source IDs | Require 100% and 0 unexpected | **22/24 = 91.67%**, HOLD. |
| `RAW_DELIVERY_UNIQUENESS` | Composite logical key of deliveries | 0 duplicates in current projection | E05/E14 retries, deduplicate. |
| `CUSTOMER_REQUIRED_FOR_SETTLED` | 20 SETTLED source orders | 0 missing: hard | **7/20 = 35.00%**, BLOCK. |
| `CONTACT_EMAIL_MISSING` | 24 source orders | Warn if >20% | **6/24 = 25.00%**, WARN. |
| `EMAIL_FORMAT_VALID` | 18 nonmissing emails | Warn if invalid >0 | **1/18≈5.56%**, E11. |
| `AMOUNT_REQUIRED_FOR_SETTLED` | 20 SETTLED orders | 0 missing: hard | **2/20 = 10.00%**, BLOCK. |
| `AMOUNT_POSITIVE_FOR_SETTLED` | 18 nonmissing SETTLED amounts | 0 non-positive | **E10/E21**, validity FAIL. |
| `MEANINGFUL_CUSTOMER_CARDINALITY` | Source normalized values | No "higher is better" threshold | **4/17 distinct/present**. |

Thresholds are **classroom assumptions**. Obtain source/consumer owner approval before production deployment. Missingness belongs to completeness; invalid email/amount belongs to validity; a present customer ID failing FK is a consistency issue—never equate passing completeness with good overall quality.

### 10.2. Two Independent Quality Gates

~~~sql
WITH missing_expected AS (
    SELECT * FROM dq_expected_keys
    EXCEPT SELECT * FROM dq_delivered_keys
),
unexpected_raw AS (
    SELECT * FROM dq_delivered_keys
    EXCEPT SELECT * FROM dq_expected_keys
),
duplicate_raw AS (
    SELECT
        source_snapshot_id,business_date,tenant_id,order_id
    FROM dq_raw_deliveries
    GROUP BY
        source_snapshot_id,business_date,tenant_id,order_id
    HAVING COUNT(*)>1
),
quality AS (
    SELECT
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
        ) AS eligible_settled,
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND customer_is_missing
        ) AS required_customer_missing,
        COUNT(*) FILTER (
            WHERE business_status='SETTLED'
              AND amount_is_missing
        ) AS required_amount_missing
    FROM dq_profile_normalized
    WHERE population='SOURCE'
)
SELECT
    (SELECT COUNT(*) FROM missing_expected)
        AS missing_source_ids,
    (SELECT COUNT(*) FROM unexpected_raw)
        AS unexpected_raw_ids,
    (SELECT COUNT(*) FROM duplicate_raw)
        AS duplicate_key_groups,
    quality.*,
    CASE
        WHEN EXISTS (SELECT 1 FROM missing_expected)
          OR EXISTS (SELECT 1 FROM unexpected_raw)
          OR EXISTS (SELECT 1 FROM duplicate_raw)
            THEN 'HOLD_RECONCILIATION'
        ELSE 'RECONCILED'
    END AS delivery_gate,
    CASE
        WHEN eligible_settled=0
            THEN 'NO_ELIGIBLE'
        WHEN required_customer_missing>0
          OR required_amount_missing>0
            THEN 'BLOCK_REQUIRED_FIELD'
        ELSE 'PASS_REQUIRED_FIELDS'
    END AS field_gate
FROM quality;
~~~

Expected: **2 missing source IDs**, **1 unexpected ID**, **2 duplicate groups**, **20 eligible**, **7 missing customer**, **2 missing amount**. Result: **`delivery_gate=HOLD_RECONCILIATION`** and **`field_gate=BLOCK_REQUIRED_FIELD`**.

A gate relying solely on missingness percentage while ignoring source coverage can falsely PASS when defective records simply **never arrived**. Conversely, receiving all 24 IDs with 7 missing customer IDs still fails the hard contract.

### 10.3. Distinct Remediation per Defect Type

- **E08/E22 never arrived in raw**: replay from exact source offset/version, verify idempotency and manifest parity; never fabricate records to fill counts.
- **E99 outside manifest**: isolate from current projection, preserve raw evidence, trace producer/CDC.
- **E05/E14 retries**: exclude excess deliveries from current logical projection without deleting audit rows.
- **7 missing customer IDs**: ask source owner to investigate and fix in authoritative source; never backfill A01/B01 by tenant automatically.
- **E04/E17 NULL amount**: missing-rule FAIL when SETTLED; do not fill 0/AVG; quarantine/HOLD per policy.
- **E10/E21 non-positive amount**: validity FAIL, not counted as missing.
- **E11 malformed email**: separate format issue, not treated as NULL.
- **Zero population or unfinalized manifest**: return `NO_POPULATION/HOLD_EVIDENCE`, never `0% missing = PASS`.

Specifically, **E22 both has a NULL customer in source and failed to arrive in raw**: profiling raw alone makes this entire record **vanish from both numerator and denominator**. An independent source manifest is therefore essential before any publication decision.

### 10.4. Report Must Preserve Audit Metadata

~~~text
DATA_QUALITY / DATA_PROFILING
dataset=orders_fixture
source_snapshot=SRC-PROFILE-v1
assessment_as_of=2026-12-10T12:00:00+07:00
logical_grain=business_date,tenant_id,order_id
normalization_policy=PROFILE-CUSTOMER-v1
source_expected_rows=24
source_logical_rows=24
raw_physical_deliveries=25
raw_distinct_order_ids=23
received_expected_source_ids=22
source_coverage_pct=91.67
missing_source_ids=2
unexpected_raw_ids=1
duplicate_raw_key_groups=2
source_customer_nonnull_sql=21
source_customer_raw_distinct=7
source_customer_meaningful_distinct=4
source_customer_missing=7
source_customer_missing_pct=29.17
source_email_missing=6
source_amount_missing=2
settled_eligible=20
settled_required_customer_missing=7
delivery_gate=HOLD_RECONCILIATION
field_gate=BLOCK_REQUIRED_FIELD
consumer_publish_approval=PENDING
~~~

This is an **illustrative report**, not a source signature or production certification. Persist raw numerators/denominators, source snapshot, and normalization version. Never put real customer IDs/emails into metric labels; detailed evidence belongs in a store with ACLs, encryption, and retention controls.

---

## 11. Exact vs. Approximate Distinct Counts at Scale

### 11.1. Exact Distinct Cost Scales with Cardinality

`COUNT(DISTINCT field)` typically requires sorting, hashing, or equivalent state proportional to **distinct count, memory, and engine settings**. `COUNT(*)` has different semantics/cost, with no guarantee `COUNT(1)` is faster than `COUNT(*)`. When profiling performance, measure in a properly authorized test environment with `EXPLAIN (ANALYZE, BUFFERS)`; avoid ad-hoc heavy scans on production.

`COUNT(DISTINCT customer_id)` across two partitions cannot be summed mechanically: tenant A repeats A01/A02 across both days, and tenant B repeats B01/B02. Summing the four scopes `2+2+2+2=8` **doubles** the true source-wide distinct customers (**4**).

### 11.2. When Is Approximate Distinct Acceptable?

Sketching algorithms such as **HyperLogLog** estimate distinct counts in bounded state, depending on installed extensions/libraries. However:

1. Label results explicitly as **estimate**, including error bound/precision and merge support.
2. Use only when consumers/monitors tolerate approximation; never use approximate counts to prove **zero business-key duplicates**.
3. Never sum estimates across partitions when keys overlap; merge sketches per algorithm rules.
4. Account for sketch/sampling error in thresholds and drift analysis.
5. Sketches cannot detect missing source IDs without an independent manifest.

This lesson uses PostgreSQL `COUNT(DISTINCT ...)` and Java `HashSet` for **exact results on a small fixture**.

### 11.3. High or Low Cardinality Is Neither Good Nor Bad by Itself

| Field | Observation | Proper conclusion |
| --- | --- | --- |
| `customer_id` | 4 distinct across 24 orders | Potentially valid since one customer places multiple orders. |
| `order_id` | 24 distinct across 24 source rows | Fixture identity contract satisfied. |
| `delivery_id` | 25 distinct across 25 raw deliveries | Does not prove absence of retries for the same order ID. |
| `UNKNOWN` | Counted raw as one distinct value | May be a missingness placeholder per contract. |
| `email` | 18 nonmissing, 6 missing | Email cardinality does not substitute for completeness. |
| `country_code` | Few distinct across many rows | Normal when operating in few countries. |
| `UUID` | Very high distinct count | Does not prove absence of duplicated business objects. |

### 11.4. Java Memory and Parallel Aggregation

With `N` rows, `G` scope keys, and `K` distinct values:

- `Map<GroupKey,Counters>` holds O(G) group state, rather than `groupingBy(...,toList())` holding O(N) source records when only counts are needed.
- Exact distinct `HashSet` requires up to O(K) state; when K≈N, use external key indexes/sorting or bounded partitioning.
- `PriorityQueue(topK)` bounds only **investigation samples**, never replacing persistence of all critical findings.
- Raw numerators/denominators merge additively **only across disjoint record partitions**. Distinct counts require set union or mergeable sketches, never addition.
- Retries require identity deduplication; late UPDATE/DELETE events must retract prior contributions before adding new versions.
- Never put source `email/customer/order_id` into time-series metric labels: high cardinality causes OOMs and data leaks.
- When state/memory budgets are exceeded: spill, apply backpressure, or HOLD; **never silently drop records** just to keep dashboards green.

---

## 12. Java 17: Computing Row Counts, Distincts, and Missing Rates

The Java program builds the 24 source orders, constructs the 25 raw physical deliveries, normalizes fields per fixture policy, and computes **row counts, distinct sets, missing counts, percentages, and exact source coverage**. It uses `HashSet` for exact cardinality because the fixture is small; it does **not** represent a memory-bounded design for massive scale.

When practicing, save as `RowDistinctMissingProfile.java` and run with **Java 17** in a test environment:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public class RowDistinctMissingProfile {

    record Order(
        LocalDate day, String tenant, String id,
        String status, String customer, String email,
        BigDecimal amount
    ) {}

    record Delivery(String deliveryId, Order order) {}

    record Scope(LocalDate day, String tenant) {}

    record LogicalKey(
        LocalDate day, String tenant, String orderId
    ) {}

    record Coverage(
        int physicalRows, int distinctDelivered,
        int expectedRows, int receivedExpected,
        Set<LogicalKey> missing,
        Set<LogicalKey> unexpected,
        Set<LogicalKey> duplicated
    ) {}

    static final Pattern EMAIL_FORMAT = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );

    static void expect(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static BigDecimal vnd(long value) {
        return BigDecimal.valueOf(value);
    }

    static String id(int n) {
        return String.format(Locale.ROOT, "E%02d", n);
    }

    static Scope scope(Order o) {
        return new Scope(o.day(), o.tenant());
    }

    static LogicalKey key(Order o) {
        return new LogicalKey(
            o.day(), o.tenant(), o.id()
        );
    }

    static Order sourceOrder(int n) {
        LocalDate day = LocalDate.parse(
            n <= 12 ? "2026-12-09" : "2026-12-10"
        );

        String tenant =
            (n <= 6 || (n >= 13 && n <= 18))
            ? "A" : "B";

        String status =
            Set.of(6,12,18,24).contains(n)
            ? "CANCELLED" : "SETTLED";

        String customer;
        if (Set.of(3,14,22).contains(n)) {
            customer = null;
        } else if (Set.of(5,19).contains(n)) {
            customer = "";
        } else if (n == 9) {
            customer = "   ";
        } else if (n == 17) {
            customer = "UNKNOWN";
        } else {
            customer = tenant +
                (n % 2 == 0 ? "02" : "01");
        }

        String email;
        if (Set.of(2,8,16,23).contains(n)) {
            email = null;
        } else if (n == 6) {
            email = "";
        } else if (n == 20) {
            email = "   ";
        } else if (n == 11) {
            email = "not-an-email";
        } else {
            email = "user" + n + "@example.test";
        }

        BigDecimal amount;
        if (Set.of(4,17).contains(n)) {
            amount = null;
        } else if (n == 10) {
            amount = vnd(0);
        } else if (n == 21) {
            amount = vnd(-50000);
        } else {
            amount = vnd(n * 100000L);
        }

        return new Order(
            day, tenant, id(n), status,
            customer, email, amount
        );
    }

    static List<Order> sourceSnapshot() {
        List<Order> source = new ArrayList<>();
        for (int n = 1; n <= 24; n++) {
            source.add(sourceOrder(n));
        }
        return List.copyOf(source);
    }

    static List<Delivery> rawDeliveries(
        List<Order> source
    ) {
        List<Delivery> result = new ArrayList<>();

        for (Order order : source) {
            if (Set.of("E08","E22")
                    .contains(order.id())) continue;
            result.add(
                new Delivery("raw-" + order.id(), order)
            );
        }

        for (String retryId : List.of("E05","E14")) {
            Order original = source.stream()
                .filter(o -> o.id().equals(retryId))
                .findFirst().orElseThrow();

            result.add(
                new Delivery("retry-" + retryId, original)
            );
        }

        Order extra = new Order(
            LocalDate.parse("2026-12-10"),
            "B","E99","SETTLED","B01",
            "user99@example.test",vnd(990000)
        );

        result.add(new Delivery("raw-E99",extra));
        return List.copyOf(result);
    }

    // Source manifest independently declared from raw.
    static Map<Scope,Set<String>> manifest() {
        Map<Scope,Set<String>> result = new HashMap<>();

        result.put(
            new Scope(LocalDate.parse("2026-12-09"),"A"),
            Set.of("E01","E02","E03","E04","E05","E06")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-09"),"B"),
            Set.of("E07","E08","E09","E10","E11","E12")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-10"),"A"),
            Set.of("E13","E14","E15","E16","E17","E18")
        );
        result.put(
            new Scope(LocalDate.parse("2026-12-10"),"B"),
            Set.of("E19","E20","E21","E22","E23","E24")
        );
        return Map.copyOf(result);
    }

    static String customerMissingReason(String raw) {
        if (raw == null) return "SQL_NULL";

        String trimmed = raw.strip();
        if (trimmed.isEmpty()) {
            return raw.isEmpty()
                ? "EMPTY" : "WHITESPACE";
        }

        if (trimmed.equalsIgnoreCase("UNKNOWN")) {
            return "SENTINEL";
        }
        return "PRESENT";
    }

    static String cleanCustomer(String raw) {
        if (!customerMissingReason(raw)
                .equals("PRESENT")) return null;

        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static boolean emailMissing(String email) {
        return email == null || email.strip().isEmpty();
    }

    static String cleanEmail(String email) {
        if (emailMissing(email)) return null;
        return email.strip().toLowerCase(Locale.ROOT);
    }

    static final class Profile {
        long rows;
        long settled;
        long cancelled;

        long customerSqlNonNull;
        long customerNull;
        long customerBlankOrWhitespace;
        long customerSentinel;
        long customerMissing;
        long customerPresent;

        long emailNull;
        long emailMissingCount;
        long emailPresent;
        long emailFormatValid;
        long emailFormatInvalid;

        long amountNonNull;
        long amountMissing;
        long amountZero;
        long amountNegative;

        long rowsAnyMissing;
        long rowsTwoOrMoreMissing;
        long missingCells;

        long settledCustomerMissing;
        long settledEmailMissing;
        long settledAmountMissing;

        BigDecimal amountSum = BigDecimal.ZERO;

        final Set<String> rawDistinctCustomers =
            new HashSet<>();
        final Set<String> meaningfulCustomers =
            new HashSet<>();
        final Set<String> rawDistinctEmails =
            new HashSet<>();
        final Set<String> meaningfulEmails =
            new HashSet<>();
        final Set<LogicalKey> distinctOrders =
            new HashSet<>();

        void add(Order order) {
            rows = Math.addExact(rows,1L);

            if (order.status().equals("SETTLED")) {
                settled = Math.addExact(settled,1L);
            } else {
                cancelled = Math.addExact(cancelled,1L);
            }

            distinctOrders.add(key(order));

            String customer = order.customer();
            String customerReason =
                customerMissingReason(customer);
            boolean missCustomer =
                !customerReason.equals("PRESENT");

            if (customer == null) {
                customerNull++;
            } else {
                customerSqlNonNull++;
                rawDistinctCustomers.add(customer);
            }

            if (customerReason.equals("EMPTY")
                || customerReason.equals("WHITESPACE")) {
                customerBlankOrWhitespace++;
            }
            if (customerReason.equals("SENTINEL")) {
                customerSentinel++;
            }

            if (missCustomer) {
                customerMissing++;
            } else {
                customerPresent++;
                meaningfulCustomers.add(
                    cleanCustomer(customer)
                );
            }

            String email = order.email();
            if (email == null) {
                emailNull++;
            } else {
                rawDistinctEmails.add(email);
            }

            boolean missEmail = emailMissing(email);
            if (missEmail) {
                emailMissingCount++;
            } else {
                emailPresent++;
                String norm = cleanEmail(email);
                meaningfulEmails.add(norm);
                if (EMAIL_FORMAT.matcher(norm).matches()) {
                    emailFormatValid++;
                } else {
                    emailFormatInvalid++;
                }
            }

            boolean missAmount = order.amount() == null;
            if (missAmount) {
                amountMissing++;
            } else {
                amountNonNull++;
                amountSum = amountSum.add(order.amount());
                if (order.amount().signum() == 0) {
                    amountZero++;
                } else if (order.amount().signum() < 0) {
                    amountNegative++;
                }
            }

            int missed =
                (missCustomer ? 1 : 0)
                + (missEmail ? 1 : 0)
                + (missAmount ? 1 : 0);

            missingCells += missed;
            if (missed >= 1) rowsAnyMissing++;
            if (missed >= 2) rowsTwoOrMoreMissing++;

            if (order.status().equals("SETTLED")) {
                if (missCustomer) settledCustomerMissing++;
                if (missEmail) settledEmailMissing++;
                if (missAmount) settledAmountMissing++;
            }
        }
    }

    static Profile profileOrders(List<Order> orders) {
        Profile out = new Profile();
        for (Order order : orders) {
            out.add(order);
        }
        return out;
    }

    static Profile profileDeliveries(
        List<Delivery> deliveries
    ) {
        Profile out = new Profile();
        for (Delivery delivery : deliveries) {
            out.add(delivery.order());
        }
        return out;
    }

    static Map<Scope,Profile> profilesByScope(
        List<Order> orders
    ) {
        Map<Scope,Profile> result = new HashMap<>();
        for (Order o : orders) {
            result.computeIfAbsent(
                scope(o),unused -> new Profile()
            ).add(o);
        }
        return result;
    }

    static void verifySourceManifest(
        List<Order> source,
        Map<Scope,Set<String>> expected
    ) {
        Map<Scope,Set<String>> unmatched = new HashMap<>();
        for (var entry : expected.entrySet()) {
            unmatched.put(
                entry.getKey(),
                new HashSet<>(entry.getValue())
            );
        }

        for (Order order : source) {
            Set<String> scopeExpected =
                unmatched.get(scope(order));
            expect(
                scopeExpected != null
                    && scopeExpected.remove(order.id()),
                "SOURCE_MISSING_EXTRA_OR_DUPLICATE"
            );
        }

        for (Set<String> remaining : unmatched.values()) {
            expect(
                remaining.isEmpty(),
                "SOURCE_MANIFEST_GAP"
            );
        }
    }

    static Coverage verifyDeliveryCoverage(
        List<Delivery> deliveries,
        Map<Scope,Set<String>> manifest
    ) {
        Set<LogicalKey> expected = new HashSet<>();
        for (var entry : manifest.entrySet()) {
            Scope scope = entry.getKey();
            for (String id : entry.getValue()) {
                expected.add(new LogicalKey(
                    scope.day(),scope.tenant(),id
                ));
            }
        }

        Map<LogicalKey,Integer> seen = new HashMap<>();
        Set<String> deliveryIdentity = new HashSet<>();
        for (Delivery delivery : deliveries) {
            expect(
                deliveryIdentity.add(delivery.deliveryId()),
                "DUPLICATE_PHYSICAL_DELIVERY_ID"
            );
            seen.merge(
                key(delivery.order()),
                1,Math::addExact
            );
        }

        Set<LogicalKey> received =
            new HashSet<>(seen.keySet());

        Set<LogicalKey> missing = new HashSet<>(expected);
        missing.removeAll(received);

        Set<LogicalKey> unexpected = new HashSet<>(received);
        unexpected.removeAll(expected);

        Set<LogicalKey> duplicated = new HashSet<>();
        for (var entry : seen.entrySet()) {
            if (entry.getValue() > 1) {
                duplicated.add(entry.getKey());
            }
        }

        return new Coverage(
            deliveries.size(),received.size(),
            expected.size(),expected.size()-missing.size(),
            Set.copyOf(missing),
            Set.copyOf(unexpected),
            Set.copyOf(duplicated)
        );
    }

    static String percent(long numerator,long denominator) {
        if (denominator==0) return "NO_POPULATION";
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void verifyScope(
        Map<Scope,Profile> scopes,
        String day,String tenant,
        long expectedRows,long missingCustomer,
        long missingEmail,long missingAmount
    ) {
        Profile p = scopes.get(
            new Scope(LocalDate.parse(day),tenant)
        );
        expect(p!=null,"SCOPE_NOT_FOUND");
        expect(
            p.rows==expectedRows
                && p.customerMissing==missingCustomer
                && p.emailMissingCount==missingEmail
                && p.amountMissing==missingAmount
                && p.meaningfulCustomers.size()==2,
            "SCOPE_GOLDEN_"+day+"_"+tenant
        );
    }

    public static void main(String[] args) {
        List<Order> source = sourceSnapshot();
        List<Delivery> raw = rawDeliveries(source);

        Map<Scope,Set<String>> expected = manifest();
        verifySourceManifest(source,expected);

        Profile s = profileOrders(source);
        Profile r = profileDeliveries(raw);

        expect(
            s.rows==24 && s.settled==20
                && s.cancelled==4
                && s.distinctOrders.size()==24,
            "SOURCE_ROW_GRAIN"
        );

        expect(
            s.customerNull==3
                && s.customerBlankOrWhitespace==3
                && s.customerSentinel==1
                && s.customerMissing==7
                && s.customerSqlNonNull==21
                && s.customerPresent==17
                && s.rawDistinctCustomers.size()==7
                && s.meaningfulCustomers.size()==4,
            "SOURCE_CUSTOMER_COUNTS"
        );

        expect(
            s.emailNull==4
                && s.emailMissingCount==6
                && s.emailPresent==18
                && s.emailFormatValid==17
                && s.emailFormatInvalid==1
                && s.rawDistinctEmails.size()==20,
            "SOURCE_EMAIL_COUNTS"
        );

        expect(
            s.amountMissing==2
                && s.amountNonNull==22
                && s.amountZero==1
                && s.amountNegative==1
                && s.amountSum.compareTo(
                    vnd(24750000)
                )==0,
            "SOURCE_AMOUNT_COUNTS"
        );

        expect(
            s.rowsAnyMissing==14
                && s.rowsTwoOrMoreMissing==1
                && s.missingCells==15
                && s.settledCustomerMissing==7
                && s.settledEmailMissing==5
                && s.settledAmountMissing==2,
            "SOURCE_MISSING_UNITS"
        );

        expect(
            r.rows==25
                && r.distinctOrders.size()==23
                && r.customerSqlNonNull==22
                && r.customerMissing==8
                && r.rawDistinctCustomers.size()==7
                && r.meaningfulCustomers.size()==4
                && r.emailMissingCount==5
                && r.amountMissing==2
                && r.amountSum.compareTo(
                    vnd(24640000)
                )==0,
            "RAW_PHYSICAL_PROFILE"
        );

        var sourceScopes = profilesByScope(source);
        verifyScope(
            sourceScopes,"2026-12-09","A",6,2,2,1
        );
        verifyScope(
            sourceScopes,"2026-12-09","B",6,1,1,0
        );
        verifyScope(
            sourceScopes,"2026-12-10","A",6,2,1,1
        );
        verifyScope(
            sourceScopes,"2026-12-10","B",6,2,2,0
        );

        Coverage coverage =
            verifyDeliveryCoverage(raw,expected);

        expect(
            coverage.physicalRows()==25
                && coverage.distinctDelivered()==23
                && coverage.expectedRows()==24
                && coverage.receivedExpected()==22
                && coverage.missing().size()==2
                && coverage.unexpected().size()==1
                && coverage.duplicated().size()==2,
            "SOURCE_DELIVERY_RECONCILIATION"
        );

        expect(
            coverage.missing().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-09"),"B","E08"
                )
            ) && coverage.missing().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"B","E22"
                )
            ) && coverage.unexpected().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"B","E99"
                )
            ) && coverage.duplicated().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-09"),"A","E05"
                )
            ) && coverage.duplicated().contains(
                new LogicalKey(
                    LocalDate.parse("2026-12-10"),"A","E14"
                )
            ),
            "EXACT_SOURCE_ID_SETS"
        );

        expect(
            percent(s.customerMissing,s.rows)
                .equals("29.17%")
                && percent(r.customerMissing,r.rows)
                    .equals("32.00%")
                && percent(
                    s.settledCustomerMissing,s.settled
                ).equals("35.00%")
                && percent(0,0).equals("NO_POPULATION"),
            "PERCENTAGE_DENOMINATOR"
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE ROWS=%d SETTLED=%d CANCELLED=%d "
            +"DISTINCT_ORDER_IDS=%d%n",
            s.rows,s.settled,s.cancelled,
            s.distinctOrders.size()
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE CUSTOMER SQL_NONNULL=%d RAW_DISTINCT=%d "
            +"CLEAN_DISTINCT=%d MISSING=%d RATE=%s%n",
            s.customerSqlNonNull,
            s.rawDistinctCustomers.size(),
            s.meaningfulCustomers.size(),
            s.customerMissing,
            percent(s.customerMissing,s.rows)
        );

        System.out.printf(
            Locale.ROOT,
            "SOURCE EMAIL MISSING=%d FORMAT_VALID=%d "
            +"BAD_FORMAT=%d AMOUNT_MISSING=%d "
            +"AMOUNT_SUM_VND=%s%n",
            s.emailMissingCount,
            s.emailFormatValid,s.emailFormatInvalid,
            s.amountMissing,s.amountSum.toPlainString()
        );

        System.out.printf(
            Locale.ROOT,
            "RAW PHYSICAL=%d DISTINCT_DELIVERED=%d "
            +"RECEIVED_EXPECTED=%d/%d MISSING=%d "
            +"EXTRA=%d DUP_GROUPS=%d%n",
            coverage.physicalRows(),
            coverage.distinctDelivered(),
            coverage.receivedExpected(),
            coverage.expectedRows(),
            coverage.missing().size(),
            coverage.unexpected().size(),
            coverage.duplicated().size()
        );

        System.out.printf(
            Locale.ROOT,
            "RAW CUSTOMER_MISSING=%d RATE=%s "
            +"EMAIL_MISSING=%d AMOUNT_SUM_VND=%s%n",
            r.customerMissing,
            percent(r.customerMissing,r.rows),
            r.emailMissingCount,r.amountSum.toPlainString()
        );

        System.out.printf(
            Locale.ROOT,
            "SETTLED CUSTOMER_REQUIRED_MISSING=%d/%d RATE=%s%n",
            s.settledCustomerMissing,s.settled,
            percent(s.settledCustomerMissing,s.settled)
        );

        System.out.println("ALL_PROFILING_ASSERTIONS_PASS");
    }
}
~~~

### 12.1. Expected Java Output

~~~text
SOURCE ROWS=24 SETTLED=20 CANCELLED=4 DISTINCT_ORDER_IDS=24
SOURCE CUSTOMER SQL_NONNULL=21 RAW_DISTINCT=7 CLEAN_DISTINCT=4 MISSING=7 RATE=29.17%
SOURCE EMAIL MISSING=6 FORMAT_VALID=17 BAD_FORMAT=1 AMOUNT_MISSING=2 AMOUNT_SUM_VND=24750000
RAW PHYSICAL=25 DISTINCT_DELIVERED=23 RECEIVED_EXPECTED=22/24 MISSING=2 EXTRA=1 DUP_GROUPS=2
RAW CUSTOMER_MISSING=8 RATE=32.00% EMAIL_MISSING=5 AMOUNT_SUM_VND=24640000
SETTLED CUSTOMER_REQUIRED_MISSING=7/20 RATE=35.00%
ALL_PROFILING_ASSERTIONS_PASS
~~~

Compile and run in a Java 17 test environment via:

~~~text
javac -encoding UTF-8 RowDistinctMissingProfile.java
java RowDistinctMissingProfile
~~~

**Verification meaning:** Java reconstructs the fixture and checks expected milestones with assertions rather than connecting to a live source or executing SQL. Matching figures across both implementations serve as a **lesson logic cross-check**, not proof of business truth or formal academic QA.

### 12.2. Points Where SQL and Java Must Align

| Topic | PostgreSQL | Java 17 | Usage condition |
| --- | --- | --- | --- |
| SQL NULL | `IS NULL` | `==null` | Do not confuse with empty. |
| Blank | `BTRIM(x)=''` | `strip().isEmpty()` | Unicode rules require golden tests. |
| Placeholder | `UPPER(BTRIM(x))='UNKNOWN'` | `equalsIgnoreCase("UNKNOWN")` | Apply only when approved by owner. |
| Exact distinct | `COUNT(DISTINCT x)` | `HashSet<String>` | Exclude NULLs appropriately. |
| Distinct key namespace | GROUP BY composite key | `LogicalKey` record | Preserve tenant/date/source identity. |
| Percentage | `ROUND(...,2)` | `BigDecimal` half-up | Persist numerator and denominator. |
| SQL numeric amount | `numeric(16,0)` | `BigDecimal` | Never use floating point for money. |
| Missing count | `COUNT(*) FILTER` | Counter with predicate | Match population/applicability. |
| Missing source ID | `EXCEPT` exact key sets | Set difference | Never infer from NULL fields. |
| Duplicate deliveries | `GROUP BY logical key` | `Map<LogicalKey,Integer>` | Never count retries as logical rows. |

In the fixture, emails/domains are synthetic and normalization is tested on ASCII only. For Unicode whitespace and Unicode case folding, `BTRIM` and `String.strip()` can diverge; production requires bilingual/Unicode tests and versioned normalization.

---

## 13. SQL Assertions and Golden Tests for the Fixture

### 13.1. Assertions Must Do More Than Check That Reports "Look Reasonable"

After running all SQL blocks, verify once against the **created TEMP tables and views**:

~~~sql
DO $$
DECLARE
    src RECORD;
    raw RECORD;
    missing_expected bigint;
    unexpected_raw bigint;
    duplicated_raw bigint;
BEGIN
    SELECT
        COUNT(*) AS n_rows,
        COUNT(DISTINCT order_id) AS n_distinct_orders,
        COUNT(customer_id) AS customer_sql_nonnull,
        COUNT(DISTINCT customer_id) AS customer_raw_distinct,
        COUNT(DISTINCT customer_clean)
            AS customer_clean_distinct,
        COUNT(*) FILTER (
            WHERE customer_is_missing
        ) AS customer_missing,
        COUNT(*) FILTER (
            WHERE email_is_missing
        ) AS email_missing,
        COUNT(*) FILTER (
            WHERE amount_is_missing
        ) AS amount_missing,
        COALESCE(SUM(amount_vnd),0) AS amount_total
    INTO src
    FROM dq_profile_normalized
    WHERE population='SOURCE';

    SELECT
        COUNT(*) AS n_rows,
        COUNT(DISTINCT order_id) AS n_distinct_orders,
        COUNT(*) FILTER (
            WHERE customer_is_missing
        ) AS customer_missing,
        COUNT(*) FILTER (
            WHERE email_is_missing
        ) AS email_missing,
        COALESCE(SUM(amount_vnd),0) AS amount_total
    INTO raw
    FROM dq_profile_normalized
    WHERE population='RAW_DELIVERY';

    SELECT COUNT(*)
    INTO missing_expected
    FROM (
        SELECT * FROM dq_expected_keys
        EXCEPT SELECT * FROM dq_delivered_keys
    ) keys;

    SELECT COUNT(*)
    INTO unexpected_raw
    FROM (
        SELECT * FROM dq_delivered_keys
        EXCEPT SELECT * FROM dq_expected_keys
    ) keys;

    SELECT COUNT(*)
    INTO duplicated_raw
    FROM (
        SELECT
            source_snapshot_id,business_date,
            tenant_id,order_id
        FROM dq_raw_deliveries
        GROUP BY
            source_snapshot_id,business_date,
            tenant_id,order_id
        HAVING COUNT(*)>1
    ) duplicate_groups;

    IF src.n_rows<>24
       OR src.n_distinct_orders<>24
       OR src.customer_sql_nonnull<>21
       OR src.customer_raw_distinct<>7
       OR src.customer_clean_distinct<>4
       OR src.customer_missing<>7
       OR src.email_missing<>6
       OR src.amount_missing<>2
       OR src.amount_total<>24750000 THEN
        RAISE EXCEPTION
            'SOURCE profiling fixture invariant failed';
    END IF;

    IF raw.n_rows<>25
       OR raw.n_distinct_orders<>23
       OR raw.customer_missing<>8
       OR raw.email_missing<>5
       OR raw.amount_total<>24640000
       OR missing_expected<>2
       OR unexpected_raw<>1
       OR duplicated_raw<>2 THEN
        RAISE EXCEPTION
            'RAW delivery/manifest fixture invariant failed';
    END IF;

    RAISE NOTICE
        'ALL_PROFILING_SQL_FIXTURE_ASSERTIONS_PASS';
END $$;
~~~

**Never hardcode these numbers into a production gate.** These assertions verify the **synthetic fixture** model; they do not replace source manifest/offset attestation, policy versioning, independent business truth, or consumer approvals in real systems.

### 13.2. Mandatory Golden Cases

| Case | Check | Expected |
| --- | --- | --- |
| G01 | Authoritative logical rows | **24** |
| G02 | Source distinct logical order IDs | **24** |
| G03 | Source rows per date/tenant | **6** |
| G04 | SETTLED / CANCELLED | **20 / 4** |
| G05 | Source SQL `COUNT(customer_id)` | **21** |
| G06 | Source `COUNT(DISTINCT customer_id)` raw | **7** |
| G07 | Distinct meaningful customer IDs | **4** |
| G08 | SQL NULL customer IDs | **3** |
| G09 | Blank/whitespace customer IDs | **3** |
| G10 | Sentinel customer IDs | **1** |
| G11 | Total customer missing | **7** |
| G12 | Customer meaningful present | **17** |
| G13 | Customer missing share all source | **7/24=29.17%** |
| G14 | Customer required missing SETTLED | **7/20=35.00%** |
| G15 | Source email NULL | **4** |
| G16 | Email missing including blank | **6** |
| G17 | Email present | **18** |
| G18 | Email format valid among present | **17** |
| G19 | Nonmissing email invalid format | **1 (E11)** |
| G20 | Amount NULL | **2 (E04/E17)** |
| G21 | Amount 0 present | **1 (E10)** |
| G22 | Amount negative present | **1 (E21)** |
| G23 | Source `SUM(amount_vnd)` | **24,750,000 VND** |
| G24 | Source W1/A customer missing | **2/6** |
| G25 | Source W1/B customer missing | **1/6** |
| G26 | Source W2/A customer missing | **2/6** |
| G27 | Source W2/B customer missing | **2/6** |
| G28 | Missing customer Dec 09 | **3/12=25.00%** |
| G29 | Missing customer Dec 10 | **4/12=33.33%** |
| G30 | Source rows with any missing among 3 fields | **14** |
| G31 | Source rows with ≥2 missing fields | **1 (E17)** |
| G32 | Total missing cells among 3 fields | **15** |
| G33 | Raw deliveries physical count | **25** |
| G34 | Raw distinct order IDs | **23** |
| G35 | Raw meaningful distinct customers | **4** |
| G36 | Raw customer missing | **8/25=32.00%** |
| G37 | Raw email missing | **5/25=20.00%** |
| G38 | Raw `SUM(amount_vnd)` | **24,640,000 VND** |
| G39 | Expected source IDs received in raw | **22/24** |
| G40 | Source missing IDs in raw | **E08, E22** |
| G41 | Unexpected raw ID | **E99** |
| G42 | Duplicate delivery groups | **E05, E14** |
| G43 | W2/B raw distinct vs. expected | **6=6 yet missing E22 and extra E99** |
| G44 | Empty population | Count 0, rate **NULL/NO_POPULATION** |
| G45 | Wrong sentinel mapping | Must be caught by normalization-version test |
| G46 | Incomplete manifest | Must not PASS solely from 0 missing cells |
| G47 | Raw retry E05 | Must not multiply logical business count |
| G48 | Missing customer in unseen E22 | Raw-only profiling misses it; source/manifest catches it |
| G49 | Customer distinct across two days | Never SUM per-scope distinct 2+2+2+2 into 8 |
| G50 | Source/quality gate | **HOLD_RECONCILIATION + BLOCK_REQUIRED_FIELD** |

G01–G44 follow directly from the fixture; G45–G50 require semantic/fault-injection tests and owner contracts in an appropriate environment. This expected table **is not** proof that SQL/Java compiled/ran or underwent formal academic QA.

### 13.3. Property Tests and Metamorphic Tests

- **Permutation invariant:** reordering source rows leaves row/distinct/missing counts unchanged.
- **Duplicate delivery:** replaying E05 once more increases raw physical by 1, logical expected source stays 24, and physical multiplicity increments.
- **Missing source field vs. missing source ID:** fixing E22's customer NULL→B02 in the **authoritative source** lowers customer missing by 1 yet **does not** magically deliver E22 to raw.
- **Normalization test:** changing `'A01'` to `' a01 '` under TRIM+UPPER leaves meaningful distinct unchanged, while raw distinct can change.
- **Sentinel test:** changing policy so `UNKNOWN` is not missing alters numerator/denominator; requires a version/policy bridge.
- **Zero-population test:** filtering on a nonexistent tenant ⇒ 0 rows and NULL rate, no division by zero.
- **Scope key test:** source order E01 in another tenant is not automatically a duplicate when namespace includes tenant.
- **Partition merge test:** summing source row counts works for disjoint partitions; summing distinct customer counts **fails** when A01 repeats.
- **NULL value semantics:** changing NULL email to `''` raises `COUNT(email)` by 1 while policy missingness stays **unchanged**.
- **Invalid ≠ missing:** fixing E11 `not-an-email` to a valid email does not lower missing count, because it was never missing.
- **Amount zero ≠ NULL:** changing E10 from 0 to NULL raises missing amount by 1 and lowers nonpositive-present by 1.
- **Manifest gap:** dropping an entire raw partition can make raw missingness "look better"; source coverage must HOLD.
- **Raw extra swap:** swapping E22 for E99 preserves W2/B's raw distinct count; exact ID sets still catch it.
- **Late corrections:** create a new snapshot without overwriting the old snapshot's profiling report; compare under matching normalization/rule policy.
- **Multiple missing fields:** E17 contributes two missing cells yet only one affected source row.

### 13.4. Mutation Tests That Must Be Caught

1. Replacing `COUNT(*)` with `COUNT(customer_id)` and calling it row count.
2. Replacing normalized missingness with `customer_id IS NULL` alone.
3. Forgetting `BTRIM`, causing E09 to look present.
4. Forgetting the sentinel check, causing E17 to look present.
5. Treating `''` as SQL NULL and miscounting `COUNT(customer_id)`.
6. Treating `COUNT(DISTINCT customer_id)=7` as seven valid customers.
7. Summing distinct `2+2+2+2` into 8 source-wide.
8. Dividing missing customers 7 by raw 25 and calling it source missing rate.
9. Dropping the SETTLED filter and calling 7/24 the required-customer failure rate.
10. Defaulting rate to 0% when `WHERE` matches zero rows.
11. Dropping E08/E22 from the denominator because raw missed them.
12. Using E99 to "offset" E22 when W2/B raw distinct equals 6.
13. Counting E05/E14 retries as new business orders.
14. Double-counting E17 in affected source row count.
15. Adding invalid email E11 to missing count without policy backing.
16. Counting E10 amount 0 as missing instead of present-invalid.
17. Treating `SUM(amount)` as proof all expected IDs are right.
18. Dropping tenant/business day from keys when reconciling source manifests.
19. Taking `AVG(scope percent)` as global rate across unequally sized populations.
20. Attaching real customer IDs/emails to time-series metric labels.
21. Using approximate distincts to prove no duplicate hard-rule violations exist.
22. Changing normalization policy without creating a new report version.
23. Comparing an unfinalized source day with a finalized day to declare a trend.
24. Calling `groupingBy(...,toList())` in Java over 100 million rows while claiming bounded RAM.
25. Silently dropping keys when memory budgets overflow to keep metrics looking clean.
26. Merging a source partition twice after retry/crash and double-counting.

---

## 14. Runbook When Profiling Metrics Appear Contradictory

### 14.1. Incident A — Raw Distinct Count "Matches," Yet Consumer Lacks E22

**Symptom:** tenant B / Dec 10 shows raw distinct=6 and manifest expected=6.

1. Verify source snapshot, final manifest, and tenant/date time zone.
2. Compare exact `(business_date,tenant_id,order_id)` sets; find **E22 missing, E99 unexpected**.
3. Check source E22: customer is NULL; raw-only profiling would miss that defect entirely.
4. Never raise expected count to absorb E99, and never fabricate E22.
5. HOLD publication, investigate source offset and consumer impact.
6. Replay E22 from authoritative revision, isolate E99, retain raw audit.
7. Rebuild logical projection; reconcile IDs, values, and customer missing count.
8. Keep source coverage and field completeness metrics separate.
9. Record incident, owner, corrected revision, and consumer ACK.
10. Open the gate only when both source and quality requirements pass.

### 14.2. Incident B — Email Missingness "Dropped" from 25% to 20%

**Symptom:** dashboard shifted from source `6/24` to raw `5/25` without labeling population.

1. Inspect `population` metadata: SOURCE or RAW_DELIVERY?
2. Verify grain: 24 canonical vs. 25 physical deliveries.
3. E08 had NULL email yet never arrived in raw; two retries altered the raw denominator.
4. Never report "quality improved" when only the observed set changed.
5. Pin source snapshot and normalization version.
6. Use same-grain/same-population metrics to compare periods fairly.
7. Since the source still has 6 missing, keep the alert active.
8. Fix dashboard labels/denominators; check missing-source SLA.
9. Add golden test: "raw missing smaller than source missing does not prove improvement."
10. Upon real correction, persist a new source/report revision.

### 14.3. Incident C — Customer Cardinality Doubled After Deployment

**Symptom:** raw distinct jumped from 4 to 7 or higher.

1. Check which column was queried: raw `customer_id` or `customer_clean`?
2. Check whether NULL/empty/whitespace/sentinel handling runs.
3. Compare normalization policy versions, casing, and Unicode rules.
4. Check if producers started sending `' a01 '` or aliases.
5. Separate **truly new values** from representation defects.
6. Replay both snapshots under a fixed policy when measuring drift.
7. If high cardinality fills RAM, evaluate exact sets vs. sketches/external state.
8. Never delete raw evidence or drop valid values just to shrink distincts.
9. Have the owner confirm code lists and sentinels.
10. Report raw and normalized distincts side by side, versioned.

### 14.4. Incident D — Profiling Job Succeeded with Zero Rows

1. Check source manifest `expected_count`: is it actually 0?
2. If expected > 0 while observed = 0, this is a **source gap** (HOLD), not 0% missing.
3. Check partition/day, time zone, tenant filter, source cursor, and CDC offsets.
4. Check table permissions or query timeouts causing false empty results.
5. Verify `COUNT(*)=0` yields `missing_pct=NULL`, never coalesced to 0.
6. If genuinely expected=0 confirmed by owner, record `EMPTY_EXPECTED`, never 100% quality.
7. When data arrives, rerun profiling with the proper source version.
8. Check producer/customer completeness and duplicates.
9. Notify consumers if the cutoff was missed.
10. Preserve incident timeline and audit trail.

### 14.5. Incident E — SQL and Java Report Different Missing Counts

1. Check whether both ran on the exact same source snapshot, tenant, and date.
2. Check whether both handle `NULL/empty/whitespace/UNKNOWN` identically.
3. Compare PostgreSQL `BTRIM` vs. Java `String.strip()` on Unicode.
4. Compare `COUNT(column)` (skips NULL) vs. Java non-null counters.
5. Check whether Java's distinct set excludes NULL before adding.
6. Compare `UPPER` and `Locale`; Unicode case folding can diverge.
7. Check eligible denominator and CANCELLED status filtering.
8. Check for missing or extra source refs/record IDs.
9. Build boundary golden rows with owner-verified expected outputs.
10. Halt publication if rule parity diverges materially.

---

## 15. Long-Term Monitoring: Metrics, Alerts, and Trends

### 15.1. Never Report a Single Percentage Alone

An operational dashboard should drill down from global to **source snapshot → date → tenant → status → field**:

| Layer | Key metrics | Purpose |
| --- | --- | --- |
| **Manifest** | Expected source IDs, finalized partitions | Confirm denominator trustworthiness. |
| **Ingestion** | Raw physical deliveries, distinct delivered keys | Catch retries and missing/extra keys. |
| **Coverage** | Exact expected received, missing/extra IDs | Avoid confusing row count with source completeness. |
| **Field profiling** | Missing NULL/blank/sentinel, meaningful nonmissing, distinct | Quantify missing data and distribution. |
| **Validity** | Non-positive amount, invalid email syntax, invalid domain | Never treat all nonmissing values as valid. |
| **Rule eligibility** | SETTLED / CANCELLED and required denominator | Separate N/A from FAIL. |
| **Trends** | Missing share by period/scope, source state, policy version | Detect genuine drift. |
| **Remediation** | Quarantine/open issues/recheck coverage | Track defective data resolution. |
| **Consumers** | Publish revision, ACK, rollback pointer | Never close incidents before downstream matches. |
| **Resources** | Group cardinality, memory, spill, runtime, late queue | Keep pipelines stable at scale. |

A field × tenant missingness heatmap is useful, provided it displays **eligible rows**: 50% of 2 records has very different confidence from 50% of 2 million records.

### 15.2. Choosing Thresholds When Denominators Are Known

Example alert `customer_missing_share>20%`:
- Dec 09 has **3/12=25%** ⇒ alerts on source.
- Dec 10 has **4/12=33.33%** ⇒ alerts on source.
- If a new day has received only **2/12 expected IDs**, never compare directly against finalized days: trigger `HOLD_INCOMPLETE` first.
- If a scope is empty with verified finalized manifest expected=0, report `EMPTY_EXPECTED` instead of 100% quality.
- If the business changes whether `UNKNOWN` counts as missing, bump the metric version; never join trend lines across incompatible semantics.

Good alerts include **scope, numerator, denominator, source snapshot, policy version, severity, owner, and evidence ref**.

### 15.3. Controlling Source and Schema Changes

A producer might switch from `NULL` to string `'N/A'`; `COUNT(customer_id)` rises even though true completeness did not improve. Govern such changes via:

1. Versioned source contract/schema change.
2. Semantic review of whether `N/A` is a placeholder or a valid value.
3. Golden samples for SQL/Java normalizers.
4. Impact preview on missing numerators/denominators and distinct counts.
5. New rule/policy version if semantics change.
6. Parallel replay comparing both versions on the same snapshot so no fake trend appears.
7. Owner approval for quality gates and consumer contracts.
8. Canary rollout, monitoring, and rollback pointers.
9. Immutable historical profiling outputs.
10. Updated runbooks and approved alert thresholds.

### 15.4. Prevent Cardinality from Exploding Telemetry

**Never use `customer_id,contact_email,order_id,raw_payload`** directly as metric labels. They carry PII and spawn millions of time series. Restrict labels to **dataset, bounded tenant group, business_date bucket, field_name, rule_version, status**; when tenant counts are huge, use access-controlled drilldown rather than emitting every tenant as a monitoring label. Record-level evidence uses opaque IDs and ACLs.

---

## 16. Practice Exercises

Use `dq_source_orders, dq_source_manifest, dq_raw_deliveries, dq_profile_normalized, dq_expected_keys, dq_delivered_keys` and Java class `RowDistinctMissingProfile`. For mutation exercises, run on a **test copy or CTE**, then restore the fixture before checking golden outputs. Real production data is not required.

### 16.1. Distinguishing Counting Units and Distincts

1. **Concepts:** distinguish physical delivery, logical order, distinct customer, and expected source ID.
2. **SQL:** when does `COUNT(*)` differ from `COUNT(customer_id)`?
3. **NULL:** why does `COUNT(DISTINCT customer_id)` exclude NULL?
4. **Empty:** why does `''` still increment `COUNT(customer_id)`?
5. **Whitespace:** why does SQL not automatically treat `'   '` as NULL?
6. **Sentinel:** why is `'UNKNOWN'` treated as missing only when specified by the business contract?
7. **Raw distinct:** count distinct raw customer values in the source.
8. **Meaningful distinct:** count distinct customers after normalization.
9. **Distinct by scope:** why not sum `2+2+2+2=8` customers source-wide?
10. **Grain:** why does `COUNT(DISTINCT order_id)` in raw not guarantee zero retries?
11. **Identity:** if `order_id` can repeat across two tenants, what is the right key?
12. **Metrics:** is `COUNT(1)` always faster than `COUNT(*)`?

### 16.2. Missingness Definitions and Scope

13. **Missing customer:** list all seven IDs and their missingness reasons.
14. **Missing email:** list the six IDs and distinguish E11.
15. **Missing amount:** which IDs are NULL? How do E10 and E21 differ?
16. **Formula:** compute missing customer share across the entire source.
17. **Formula:** compute missing customer share across SETTLED orders.
18. **Eligible:** why is CANCELLED excluded from the required customer denominator?
19. **Null count:** from `COUNT(*)` and `COUNT(customer_id)`, compute how many SQL NULLs exist.
20. **Normalization:** write the `CASE` producing `customer_clean` and explain how to version it.
21. **Multiple fields:** why are 15 missing cells not 15 affected orders?
22. **Zero population:** what rate must filtering on a nonexistent tenant return?
23. **Email format:** is E11 missing? Which validation group does it belong to?
24. **Unicode:** why do `BTRIM` and `strip()` need parity tests?

### 16.3. Computing and Reconciling Actual Numbers

25. **Source count:** how many logical source orders and SETTLED/CANCELLED rows exist?
26. **Scope:** how many source rows exist per date/tenant?
27. **Day trend:** what are the customer missing rates on both days?
28. **Source distinct:** what is `COUNT(DISTINCT order_id)`?
29. **Source email:** how many emails are nonmissing and format-valid?
30. **Source amount:** how many are NULL, zero, negative, and what is the fixture total?
31. **Raw count:** why does raw have 25 physical rows?
32. **Raw distinct:** why does raw have only 23 distinct order IDs?
33. **Missing source:** which source IDs lack raw deliveries?
34. **Unexpected:** which ID appears in raw without being in the manifest?
35. **Retry:** which delivery keys have multiplicity >1?
36. **Source coverage:** compute 22/24 and state the pipeline conclusion.
37. **W2/B trap:** why is raw distinct=expected=6 still broken?
38. **Raw missing:** compute customer missing rate in raw.
39. **Raw email:** why is raw email missingness lower than source?
40. **Amount comparison:** compute the delta between raw and source totals, and explain why close totals do not prove accuracy.

### 16.4. Systems, Testing, and Quality Gates

41. **Java:** which data structure does the program use for exact distinct counts?
42. **Memory:** if `K≈N`, what risk arises from using `HashSet` for hundreds of millions of IDs?
43. **Approximation:** when is HyperLogLog acceptable, and when is it not?
44. **Gate:** what are the fixture's `delivery_gate` and `field_gate` outcomes?
45. **Counter:** why is `COUNT(DISTINCT customer_id)=4` not a quality PASS?
46. **Correction:** if E22 is replayed into raw with customer still NULL, which metrics change?
47. **Retry fault:** if E05 retries once more, how do physical and logical counts change?
48. **Policy change:** if `'UNKNOWN'` becomes a valid customer ID, how must trends be handled?
49. **Operations:** propose an alert for W2/B missing E22.
50. **Capstone:** design a profiling pipeline for 20 million records/day, multi-tenant, with independent source manifests, SQL/Java parity, bounded memory, PII security, retries, data corrections, per-field missing rates, exact/approx distincts, and quality gates; specify when to HOLD.

---

## 17. Reference Answers and Solution Principles

### 17.1. Hand-Verifiable Summary Figures

| Metric | Authoritative source | Raw deliveries |
| --- | ---: | ---: |
| Rows | **24** | **25** |
| Distinct order IDs | **24** | **23** |
| Customer SQL non-NULL | **21** | **22** |
| Raw distinct customer values | **7** | **7** |
| Meaningful distinct customers | **4** | **4** |
| Customer missing | **7** | **8** |
| Customer missing rate | **29.17%** | **32.00%** |
| Email missing | **6** | **5** |
| Email missing rate | **25.00%** | **20.00%** |
| Amount missing | **2** | **2** |
| Amount sum (VND) | **24,750,000** | **24,640,000** |

**Source has 24 rows / 20 SETTLED / 4 CANCELLED.** Source missing customers are **E03, E05, E09, E14, E17, E19, E22**: 3 SQL NULL (E03/E14/E22), 2 empty (E05/E19), 1 whitespace (E09), 1 sentinel (E17). `COUNT(customer_id)=21` excludes only the three NULLs, whereas normalized meaningful present=17.

**Missing emails:** E02/E06/E08/E16/E20/E23. There are 18 nonmissing emails, 17 matching the illustrative regex, with E11 nonmissing yet syntactically invalid. **NULL amount:** E04/E17; **amount 0:** E10; **negative amount:** E21. This separates completeness from validity.

### 17.2. By Scope and by Date

| Scope | Source rows | Customer missing | Email missing | Amount missing |
| --- | ---: | ---: | ---: | ---: |
| Dec 09 A | **6** | 2 | 2 | 1 |
| Dec 09 B | **6** | 1 | 1 | 0 |
| Dec 10 A | **6** | 2 | 1 | 1 |
| Dec 10 B | **6** | 2 | 2 | 0 |
| **Total** | **24** | **7** | **6** | **2** |

Dec 09 has **3/12=25.00%** customer missing; Dec 10 has **4/12=33.33%**. The jump is **8.33 percentage points**, not an "8.33% relative increase." Both days have 12 source rows with an even 6/6 tenant mix in the fixture.

**Missing cells** = 7 customer + 6 email + 2 amount = **15**, yet only **14 distinct source orders** have at least one missing field because E17 contributes two cells. When **customer is required only for SETTLED**, the actionable rate is **7/20=35.00%**, with 4 CANCELLED orders out of rule scope.

### 17.3. Source Manifest and Deliveries

- Expected source IDs **24**; raw physical **25** from dropping E08/E22 (−2), adding retries E05/E14 (+2), and adding E99 (+1).
- Raw distinct **23** = **22 expected IDs received** + **E99 unexpected**.
- Missing expected: **E08 (Dec 09 B)** and **E22 (Dec 10 B)**.
- Duplicate physical keys: **E05 (Dec 09 A)** and **E14 (Dec 10 A)**.
- Overall source coverage: **22/24=91.67%**; per scope: W1/A 100%, W1/B 83.33%, W2/A 100%, W2/B 83.33%.
- W2/B has **6 raw distinct** (E19/E20/E21/E23/E24/E99), while the manifest requires E19–E24; E22 is missing so equal counts remain wrong.
- Raw sum **24,640,000** vs. source sum **24,750,000 VND** differs by only **110,000** while retries, unexpected keys, and missing records remain unresolved.

### 17.4. Policy-Dependent Answers

**Q21:** Missing cells count at grain *(record,field)*; affected records count distinct business keys with at least one missing field. E17 has two missing fields yet is one affected record.

**Q22:** `COUNT(*)=0`, `missing_count=0`, yet `missing_pct=NULL`, reported as `NO_POPULATION`. If manifest expected > 0, trigger **HOLD_SOURCE_GAP**.

**Q37:** W2/B received 6 distinct IDs yet one was unexpected, making exact ID-set checks critical over count checks.

**Q42–43:** Exact `HashSet`/hash state takes up to O(K) where K≈N; use external key state/sorting or sketches when monitoring tolerates error. Never approximate hard uniqueness constraints.

**Q44:** `delivery_gate=HOLD_RECONCILIATION` due to 2 missing, 1 unexpected, 2 duplicate groups; `field_gate=BLOCK_REQUIRED_FIELD` due to 7 missing customers and 2 missing amounts in 20 SETTLED orders.

**Q46:** Once E22 is replayed properly into raw, coverage rises 22/24 → 23/24 and missing source IDs drop to one (E08), yet **source customer missingness stays 7** and **E22's customer ID still needs source correction**; raw missing numerator increases because a missing-field record arrived. Replay does not fix source truth.

**Q47:** One more retry of E05 raises raw physical 25→26, while distinct delivered IDs remain 23 and source logical rows remain 24; E05 multiplicity rises 2→3 while duplicate **groups** stay 2. Never call `+1 physical` `+1 logical order`.

**Q48:** Create a new normalization policy version, verify business semantics actually changed, run a fixed-policy bridge on the same snapshot, and preserve historical reports. If `UNKNOWN` becomes a valid ID, source customer missing drops by one (7→6) via **definition change**, not source data improvement.

**Q49:** Alert on `(date=10/12,tenant=B)`: expected 6, received expected 5, missing E22, unexpected E99; consumer gate must HOLD without letting raw distinct=6 bypass verification.

**Q50:** A safe design requires versioned source manifests, exact keyspace/offset reconciliation, bounded batch/state memory, approved normalization semantics, preserved raw evidence, purpose-fit exact/approximate distinct strategies, hard gates, quarantine, audit trails, consumer correction/ACKs, and privacy controls.

---

## 18. Practice Summary and Handover Checklist

### 18.1. Checklist Before Trusting Any Profiling Result

- [ ] Identified **population**: SOURCE, RAW_DELIVERY, CURRENT_ACCEPTED, or QUARANTINE?
- [ ] Defined **grain**, business-key namespace, and snapshot/cutoff?
- [ ] Manifest/source provides independent **finality and exact expected IDs**?
- [ ] Does `COUNT(*)` include retries/extra IDs?
- [ ] Is `COUNT(column)` (non-NULL only) being mistaken for nonmissing?
- [ ] Is `COUNT(DISTINCT column)` computed on raw or normalized values?
- [ ] Are NULL/empty/whitespace/sentinels handled per **field contract**?
- [ ] Is the `missing rate` denominator all-source or eligible SETTLED?
- [ ] Does an empty population emit `NO_POPULATION` instead of 0%?
- [ ] Are missing source records and missing field values reported separately?
- [ ] Are distinct counts across partitions protected from invalid SUMming?
- [ ] Is missingness separated from invalid/incorrect/inconsistent data?
- [ ] Are source/normalization/rule versions and as-of persisted?
- [ ] Are metrics built from canonical source or raw deliveries? Any retry/late skew?
- [ ] Were exact source ID sets verified beyond aggregate counts/sums?
- [ ] Are evidence, owners, quality gates, remediation, audits, and consumer approvals in place?
- [ ] Were cardinality/resource budgets and PII-safe labels verified?
- [ ] Are SQL/Java parity, golden tests, and fault scenarios designed?

### 18.2. End-of-Lab Summary Output Illustration

~~~text
DATA_QUALITY / DATA_PROFILING_LESSON
source_snapshot=SRC-PROFILE-v1
source_population=24
source_settled=20
source_cancelled=4
source_customer_raw_distinct=7
source_customer_meaningful_distinct=4
source_customer_missing=7
source_customer_missing_share=29.17%
source_settled_customer_required_missing=7/20
source_email_missing=6
source_amount_missing=2
source_rows_with_any_missing=14
raw_physical_deliveries=25
raw_distinct_delivered_ids=23
raw_expected_source_ids_received=22/24
raw_missing_source_ids=E08,E22
raw_unexpected_order_ids=E99
raw_duplicate_keys=E05,E14
delivery_gate=HOLD_RECONCILIATION
required_field_gate=BLOCK_REQUIRED_FIELD
release_approval=NOT_GRANTED
~~~

This report describes a **practice fixture** only. Never use it as evidence that a production system meets SLAs or is approved for release. Academic QA, production rollout, owner sign-off, and integration tests must be performed separately.

## Key Takeaways

**Row counts, distinct value counts, and missing rates form the foundation of data profiling, yet are meaningful only at the right grain and denominator.** `COUNT(*)` counts observed rows, `COUNT(column)` skips SQL NULLs, and `COUNT(DISTINCT column)` counts distinct non-NULL values—**never automatically excluding empty strings, whitespace, or business placeholders**. Measuring missingness requires explicit normalization and applicability rules, retaining **numerators/denominators/versions**, and separating NULL/blank/sentinel from invalid values. **A missing field inside a record is not a missing record in a pipeline**: independent source manifests and exact ID-set reconciliation are essential to expose retries, extra keys, and dropped partitions. In **DATA_QUALITY**, basic statistics must drive auditable rules, quality gates, and source remediation rather than merely decorating a dashboard.

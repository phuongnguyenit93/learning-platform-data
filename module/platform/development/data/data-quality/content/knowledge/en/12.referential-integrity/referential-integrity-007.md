# Checking Overlapping Intervals and Effective Coverage Gaps

In **DATA_QUALITY**, a price history table can have unique version keys, valid monetary amounts, and zero missing mandatory fields, yet still leave an order **unable to determine which price was effective at transaction time**. If two price rows are concurrently effective on Dec 09, a transaction can match **two versions**. If no price row covers Dec 13, a transaction can **find no reference** even though the product code exists.

This is a **temporal referential integrity** problem. Controlling it requires separating two questions: do effective intervals **overlap or contain gaps** in violation of the contract, and does each business event match the **permitted number of reference versions** at its timestamp?

This lesson belongs to the **Referential Integrity** chapter in the **DATA_QUALITY** module, guiding learners on half-open intervals, checking **overlaps/gaps** on SCD Type 2 histories, defining required coverage horizons, reconciling transactions by `event_at`, practicing with **PostgreSQL/Java 17**, and monitoring deviations. Evaluation connects to all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—rather than merely checking standard foreign keys.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain `[valid_from,valid_to)`, time boundaries, open intervals, and timezones.
2. Distinguish **contiguous**, **overlapping**, **gapped**, and **out-of-required-scope** intervals.
3. Define **grain, business key, coverage horizon, and continuity policy** before running rules.
4. Detect all overlapping interval pairs using PostgreSQL `tstzrange` and the `&&` operator.
5. Detect gaps using **interval unions** and **running maximum end**, avoiding false conclusions on nested intervals.
6. Verify whether a transaction has **exactly one** effective parent version at `event_at`; distinguish missing masters, gaps, and ambiguous references.
7. Write reproducible PostgreSQL and Java 17 examples with verifiable data and outcomes.
8. Apply overlap-prevention constraints, store metadata, classify PASS/FAIL/UNKNOWN, and support late arrivals, retroactive corrections, and backfills.

## 2. What Is Temporal Referential Integrity?

Traditional foreign keys verify **parent code existence**. Temporal links additionally require **the right parent version at the moment an event occurred**.

Suppose:

- `sku_catalog(tenant_id,sku)`: SKU catalog.
- `price_periods(tenant_id,sku,price_vnd,valid_from,valid_to)`: price history by effective interval.
- `orders(order_id,tenant_id,sku,event_at)`: orders needing the effective price at placement time.

| Check | Question | Example Defect |
|---|---|---|
| Parent key exists | Is `(tenant_id,sku)` in the catalog? | T1/P999 has not been created |
| Effective over time | Does the SKU have a price at `order.event_at`? | T1/P100 has no price on Dec 13 |
| Non-overlapping | Are multiple prices effective concurrently for the same key? | P100-B and P100-C are both effective on Dec 09 |
| Required range coverage | Is any segment uncovered within the horizon? | P200 lacks prices on Dec 04–06 |
| Reproducible | Does re-checking history at a snapshot yield the prior result? | Price version retroactively edited without audit |

**Same SKU does not guarantee same target**: T1/P100 and T2/P100 are distinct keys. One SKU can also have multiple price types like `RETAIL` and `WHOLESALE`; in that case, the effective key may need to be `(tenant_id,sku,price_type,channel)`.

Not every overlap is an error. For example, **multiple concurrent promotions** may be permitted if combination/precedence rules exist. In this lesson, assume **each `(tenant_id,sku)` may have strictly one list price at every required instant**.

## 3. Standard Representation: Half-Open Intervals

A version's effective interval is defined as:

\[
[\text{valid\_from},\ \text{valid\_to})
\]

That means **inclusive of start**, **exclusive of end**. Matching rule for event `t`:

\[
\text{valid\_from}\le t
\quad\land\quad
(\text{valid\_to is open end}\ \lor\ t<\text{valid\_to})
\]

| Two Intervals | Relationship | Conclusion |
|---|---|---|
| A `[Dec 01, Dec 05)`, B `[Dec 05, Dec 10)` | **Contiguous** | No overlap, no gap |
| B `[Dec 05, Dec 10)`, C `[Dec 09, Dec 12)` | **Overlap** | Intersection `[Dec 09, Dec 10)` |
| C `[Dec 09, Dec 12)`, D `[Dec 14, +∞)` | **Gap** | Uncovered `[Dec 12, Dec 14)` |
| A `[Dec 01, Dec 15)`, B `[Dec 05, Dec 10)` | **Containment** | All of B lies inside overlap |
| A `[Dec 10, Dec 10)` | **Empty interval** | Zero effective instants |
| A `[Dec 11, Dec 10)` | **Inverted interval** | Invalid interval data |

**Boundary example:** at exactly Dec 05 00:00, A `[01,05)` has ended and B `[05,10)` starts, so only B is selected. Never use `BETWEEN valid_from AND valid_to` with both ends inclusive, as it matches two rows at the join boundary.

In this lesson, `valid_to=NULL` means **undefined upper bound (open end)**. This is a **mandatory contract convention**; if NULL means "expiration date unknown," do not assume effectiveness extends to infinity.

Intervals must satisfy `valid_from IS NOT NULL` and `valid_to > valid_from` when end is non-null. Empty, inverted, unparseable, or zone-ambiguous intervals should be rejected/quarantined before running temporal joins.

### 3.1. Business Dates Differ from Absolute Instants

If prices change by **calendar date**, `daterange` paired with a business timezone works. If changes occur at 13:30, use `timestamptz`/`tstzrange`.

- `timestamptz` is an absolute instant; PostgreSQL formats it using the session timezone.
- `timestamp without time zone` cannot uniquely pinpoint an absolute instant without timezone rules.
- `event_at` looks up business versions; `ingested_at` only tells when the pipeline received the event.
- Examples use **Asia/Ho_Chi_Minh (UTC+07)** with explicit offsets.

Never convert a half-open interval into a closed interval by subtracting **1 second or 1 microsecond** from the end. That creates precision-dependent bugs and boundary failures.

## 4. A Gap Is Only an Error When Continuous Coverage Is Contracted

A source may lack data because **business policy allows non-effectiveness**, not due to missing data. Define policies:

| Policy | Condition | Example |
|---|---|---|
| **CONTINUOUS_REQUIRED** | Every instant in horizon must have strictly one version | List price of an active product on sale |
| **SPARSE_ALLOWED** | Empty gaps are valid | Promo schedule effective only during campaign days |
| **EVENT_DEPENDENT** | Continuity not required; reference only needed when an event queries it | Pricing mode needed only for actual transactions |
| **OUT_OF_SCOPE** | Not scored before product launch or outside monitoring period | SKU launched Dec 05; no prices required Dec 01–04 |

The horizon must never be inferred from `MIN(valid_from)` and `MAX(valid_to)` in observed data, as that **hides leading or trailing gaps**. Expected time bounds must come from an authoritative catalog, product policy, or manifest.

Illustrative contract:

| Attribute | Value |
|---|---|
| `rule_id` | `dq.price.temporal_reference.v1` |
| Price record grain | One effective interval per `(tenant_id,sku)` |
| Mandatory subjects | T1/P100, T1/P200, T2/P100 |
| Horizon | `[2026-12-01 00:00+07, 2026-12-16 00:00+07)` |
| Overlap policy | No two versions concurrently effective on the same key |
| Gap policy | `CONTINUOUS_REQUIRED` across the three keys in horizon |
| Event join | Each transaction must match strictly one version at `event_at` |
| `NULL valid_to` | No defined end bound |
| `event_at=NULL` | UNKNOWN due to missing lookup time |
| Event outside horizon | NOT_APPLICABLE |
| Evaluation time | Versioned snapshot/as-of |
| Output | PASS, FAIL, UNKNOWN, NOT_APPLICABLE + reason_code |

**Key point:** the same check suite must distinguish **interval validity errors**, **continuous coverage failures**, **overlap errors**, and **event reference errors**. They are related yet not identical.

## 5. Sample Data: Nine Price Versions Across Three Keys

Every timestamp below is **00:00 Vietnam time (UTC+07)** unless noted otherwise. All price rows have valid formats and `valid_from < valid_to` when end is set.

| period_id | Tenant/SKU | valid_from | valid_to | price_vnd |
|---|---|---|---|---:|
| **P100-A** | T1/P100 | Dec 01 | Dec 05 | 100000 |
| **P100-B** | T1/P100 | Dec 05 | Dec 10 | 110000 |
| **P100-C** | T1/P100 | Dec 09 | Dec 12 | 120000 |
| **P100-D** | T1/P100 | Dec 14 | NULL (open) | 130000 |
| **P200-A** | T1/P200 | Dec 01 | Dec 04 | 200000 |
| **P200-B** | T1/P200 | Dec 06 | Dec 09 | 210000 |
| **P200-C** | T1/P200 | Dec 09 | Dec 11 | 220000 |
| **P200-D** | T1/P200 | Dec 11 | NULL (open) | 230000 |
| **T2-A** | T2/P100 | Dec 01 | NULL (open) | 300000 |

Compact timeline diagram (`[)` denotes half-open intervals):

~~~text
T1/P100
  A: [01 -------- 05)
  B:              [05 ------------ 10)
  C:                         [09 ---------- 12)
  D:                                        [14 ---------->
                 overlap B/C: [09,10)   gap: [12,14)

T1/P200
  A: [01 -------- 04)
  B:                   [06 ------- 09)
  C:                                [09 --- 11)
  D:                                       [11 ---------->
                 gap: [04,06)      B/C and C/D contiguous

T2/P100
  T2-A: [01 ----------------------------------------------> 
~~~

**Results to detect:**

- **One overlapping pair:** P100-B and P100-C of T1/P100, intersecting `[Dec 09, Dec 10)` = **24 hours**.
- **Two gaps:** T1/P100 `[Dec 12, Dec 14)` and T1/P200 `[Dec 04, Dec 06)`, **48 hours** each.
- **Contiguous segments are not overlaps:** P100-A/B, P200-B/C, and P200-C/D.
- **T2/P100 is defect-free**, being a separate tenant with a continuous price starting Dec 01.

| Interval Metric | Result |
|---|---:|
| Total price versions | **9** |
| Overlapping interval pairs | **1** |
| Overlap duration | **24 hours** |
| Gap segments | **2** |
| Total gap-duration summed across keys | **96 hours** |
| Keys with at least one overlap or gap | **2/3 = 66.67%** |
| Keys error-free across horizon | **1/3 = 33.33%** |

**Total gap-duration across keys** is not actual wall-clock hours where "the whole system lacked data"; different keys can have gaps at overlapping times. To count hours where **at least one** SKU lacked coverage, take the timeline union instead of summing per SKU.

## 6. Checking Ten Transactions via Temporal Join

Transactions reference the price of matching `tenant_id,sku` at `event_at`.

| Order | Tenant/SKU | event_at | Valid Matching Prices | Outcome |
|---|---|---|---|---|
| **Q01** | T1/P100 | Dec 04 12:00 | 1, P100-A | **PASS** |
| **Q02** | T1/P100 | **Dec 05 00:00** | 1, P100-B | **PASS** |
| **Q03** | T1/P100 | Dec 09 12:00 | 2, B and C | **FAIL: AMBIGUOUS_REFERENCE** |
| **Q04** | T1/P100 | Dec 13 12:00 | 0 | **FAIL: EFFECTIVE_REFERENCE_GAP** |
| **Q05** | T1/P100 | **Dec 14 00:00** | 1, P100-D | **PASS** |
| **Q06** | T1/P200 | Dec 05 12:00 | 0 | **FAIL: EFFECTIVE_REFERENCE_GAP** |
| **Q07** | T1/P200 | **Dec 09 00:00** | 1, P200-C | **PASS** |
| **Q08** | T2/P100 | Dec 09 12:00 | 1, T2-A | **PASS** |
| **Q09** | T1/P200 | **Dec 01 00:00** | 1, P200-A | **PASS** |
| **Q10** | T1/P999 | Dec 09 12:00 | 0; no master | **FAIL: MISSING_MASTER_KEY** |

There are **6 PASS and 4 FAIL** across 10 evaluated transactions: **1 ambiguous due to overlap**, **2 with no effective version despite existing master**, **1 missing master key**.

**Do not use `LIMIT 1`, `MIN(price_vnd)`, or `ORDER BY updated_at DESC LIMIT 1` to turn Q03 into PASS.** That merely picks one of two prices arbitrarily; without a precedence policy and evidence, the right conclusion is **AMBIGUOUS_REFERENCE**.

If `event_at` is missing or untrusted → UNKNOWN. If an event falls outside the contracted horizon → NOT_APPLICABLE for this KPI. If an official price is retroactively corrected, check snapshot/as-of rather than rewriting old conclusions with the latest version.

## 7. PostgreSQL: Setting Up Test Data

The code below uses **TEMP** tables in a single PostgreSQL session without altering production tables. Offset `+07` is explicit to avoid depending on the connection's default timezone.

~~~sql
CREATE TEMP TABLE dq_demo_skus (
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

INSERT INTO dq_demo_skus VALUES
    ('T1','P100'), ('T1','P200'), ('T2','P100');

CREATE TEMP TABLE dq_demo_price_periods (
    period_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES dq_demo_skus (tenant_id, sku),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_demo_price_periods
    (period_id,tenant_id,sku,valid_from,valid_to,price_vnd)
VALUES
('P100-A','T1','P100',
 TIMESTAMPTZ '2026-12-01 00:00+07',
 TIMESTAMPTZ '2026-12-05 00:00+07',100000),
('P100-B','T1','P100',
 TIMESTAMPTZ '2026-12-05 00:00+07',
 TIMESTAMPTZ '2026-12-10 00:00+07',110000),
('P100-C','T1','P100',
 TIMESTAMPTZ '2026-12-09 00:00+07',
 TIMESTAMPTZ '2026-12-12 00:00+07',120000),
('P100-D','T1','P100',
 TIMESTAMPTZ '2026-12-14 00:00+07',NULL,130000),
('P200-A','T1','P200',
 TIMESTAMPTZ '2026-12-01 00:00+07',
 TIMESTAMPTZ '2026-12-04 00:00+07',200000),
('P200-B','T1','P200',
 TIMESTAMPTZ '2026-12-06 00:00+07',
 TIMESTAMPTZ '2026-12-09 00:00+07',210000),
('P200-C','T1','P200',
 TIMESTAMPTZ '2026-12-09 00:00+07',
 TIMESTAMPTZ '2026-12-11 00:00+07',220000),
('P200-D','T1','P200',
 TIMESTAMPTZ '2026-12-11 00:00+07',NULL,230000),
('T2-A','T2','P100',
 TIMESTAMPTZ '2026-12-01 00:00+07',NULL,300000);

CREATE TEMP TABLE dq_demo_orders (
    order_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    event_at TIMESTAMPTZ
);

INSERT INTO dq_demo_orders
    (order_id,tenant_id,sku,event_at)
VALUES
('Q01','T1','P100',TIMESTAMPTZ '2026-12-04 12:00+07'),
('Q02','T1','P100',TIMESTAMPTZ '2026-12-05 00:00+07'),
('Q03','T1','P100',TIMESTAMPTZ '2026-12-09 12:00+07'),
('Q04','T1','P100',TIMESTAMPTZ '2026-12-13 12:00+07'),
('Q05','T1','P100',TIMESTAMPTZ '2026-12-14 00:00+07'),
('Q06','T1','P200',TIMESTAMPTZ '2026-12-05 12:00+07'),
('Q07','T1','P200',TIMESTAMPTZ '2026-12-09 00:00+07'),
('Q08','T2','P100',TIMESTAMPTZ '2026-12-09 12:00+07'),
('Q09','T1','P200',TIMESTAMPTZ '2026-12-01 00:00+07'),
('Q10','T1','P999',TIMESTAMPTZ '2026-12-09 12:00+07');
~~~

The demo table already blocks `valid_to <= valid_from` via `CHECK`. With an **unvalidated staging table** (such as a real `stg_price_periods`), filter/quarantine invalid intervals **before** checking overlaps and gaps:

~~~sql
-- Reference query assuming a staging table exists:
SELECT *
FROM stg_price_periods
WHERE valid_from IS NULL
   OR (valid_to IS NOT NULL AND valid_to <= valid_from);
~~~

If `valid_from` is malformed, catch it right during parsing/ingestion; querying already-parsed `timestamptz` columns can no longer see invalid raw inputs.

## 8. PostgreSQL: Finding All Overlapping Interval Pairs

`tstzrange(valid_from, valid_to, '[)')` represents a half-open effective interval. Operator **`&&`** checks whether two ranges intersect. Operator **`*`** returns the intersection of two ranges.

~~~sql
SELECT
    a.tenant_id, a.sku,
    a.period_id AS left_id,
    b.period_id AS right_id,
    tstzrange(a.valid_from, a.valid_to, '[)')
      * tstzrange(b.valid_from, b.valid_to, '[)')
      AS overlap_window
FROM dq_demo_price_periods AS a
JOIN dq_demo_price_periods AS b
  ON a.tenant_id = b.tenant_id
 AND a.sku = b.sku
 AND a.period_id < b.period_id
 AND tstzrange(a.valid_from, a.valid_to, '[)')
       && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.sku, a.period_id, b.period_id;
~~~

Output contains just one pair:

| Key | left_id | right_id | Intersection |
|---|---|---|---|
| T1/P100 | P100-B | P100-C | `[Dec 09 00:00+07, Dec 10 00:00+07)` |

Condition `a.period_id < b.period_id` prevents comparing a row with itself and counting both (A,B) and (B,A). On large tables, add range indexes/operators and evaluate cost; a direct self-join over many years of history can be heavy.

### 8.1. Why Checking Adjacent Rows Alone Is Insufficient

A key has:

- A `[Dec 01, Dec 20)`
- B `[Dec 03, Dec 05)`
- C `[Dec 06, Dec 08)`

B and C do not overlap, yet **A/B and A/C both overlap**. If you only use `LAG(valid_to)` ordered by `valid_from`, C sees only B's end=Dec 05 and **misses** A still extending to Dec 20.

To list **all overlapping pairs**, use a self-join/range query. When detecting **gaps in covered regions**, use **max(end) across all preceding intervals** rather than only the immediately preceding row's end.

## 9. PostgreSQL: Finding Gaps with Running Maximum and Coverage Horizon

The query below assumes all three keys must be covered over **`[Dec 01 00:00+07, Dec 16 00:00+07)`**. Intervals are **clipped to the horizon** and sorted by start. `previous_covered_to` holds the **furthest end point across all intervals prior to the current row**.

~~~sql
WITH expected AS (
    SELECT
        s.tenant_id, s.sku,
        TIMESTAMPTZ '2026-12-01 00:00+07' AS required_from,
        TIMESTAMPTZ '2026-12-16 00:00+07' AS required_to
    FROM dq_demo_skus AS s
),
clipped AS (
    SELECT
        e.tenant_id, e.sku,
        e.required_from, e.required_to, p.period_id,
        GREATEST(p.valid_from, e.required_from) AS segment_from,
        LEAST(
            COALESCE(p.valid_to, e.required_to),
            e.required_to
        ) AS segment_to
    FROM expected AS e
    JOIN dq_demo_price_periods AS p
      ON p.tenant_id = e.tenant_id AND p.sku = e.sku
     AND p.valid_from < e.required_to
     AND (p.valid_to IS NULL OR p.valid_to > e.required_from)
),
ordered AS (
    SELECT c.*,
        MAX(segment_to) OVER (
            PARTITION BY tenant_id, sku
            ORDER BY segment_from, segment_to, period_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS previous_covered_to
    FROM clipped AS c
),
gaps_before_segments AS (
    SELECT
        tenant_id, sku,
        COALESCE(previous_covered_to, required_from) AS gap_from,
        segment_from AS gap_to
    FROM ordered
    WHERE segment_from >
          COALESCE(previous_covered_to, required_from)
),
gaps_at_end AS (
    SELECT
        e.tenant_id, e.sku,
        COALESCE(MAX(c.segment_to), e.required_from) AS gap_from,
        e.required_to AS gap_to
    FROM expected AS e
    LEFT JOIN clipped AS c
      ON c.tenant_id = e.tenant_id AND c.sku = e.sku
    GROUP BY e.tenant_id,e.sku,e.required_from,e.required_to
    HAVING COALESCE(MAX(c.segment_to), e.required_from)
           < e.required_to
),
all_gaps AS (
    SELECT * FROM gaps_before_segments
    UNION ALL
    SELECT * FROM gaps_at_end
)
SELECT
    tenant_id, sku, gap_from, gap_to,
    EXTRACT(EPOCH FROM gap_to - gap_from) / 3600.0 AS gap_hours
FROM all_gaps
ORDER BY tenant_id, sku, gap_from;
~~~

Expected output:

| tenant_id | sku | gap_from | gap_to | gap_hours |
|---|---|---|---|---:|
| T1 | P100 | Dec 12 00:00+07 | Dec 14 00:00+07 | **48** |
| T1 | P200 | Dec 04 00:00+07 | Dec 06 00:00+07 | **48** |

**Why use running maximum:** if a long interval spans shorter intervals, `MAX(segment_to)` preserves the furthest boundary seen so far and avoids falsely reporting a gap between two short intervals.

The query also catches:

- **Leading gap:** first version starts after `required_from`.
- **Trailing gap:** last version ends before `required_to`.
- **Key with zero intervals:** `gaps_at_end` reports the entire horizon missing.

The horizon **must be defined by business rules**. If an SKU only needs prices starting at `launched_at`, set `required_from` per SKU accordingly; do not flag pre-launch days as defects.

**Timezone caveat:** UTC+07 has no DST, so 2 days equal exactly 48 hours. In timezones with Daylight Saving Time, the **actual hours** in a two-calendar-day span may not equal 48. Be explicit whether KPIs measure hours or calendar days.

## 10. PostgreSQL: Temporal Join of an Event with Effective Versions

Lookup condition at `event_at`:

~~~sql
o.tenant_id = p.tenant_id
AND o.sku = p.sku
AND o.event_at >= p.valid_from
AND (p.valid_to IS NULL OR o.event_at < p.valid_to)
~~~

Use `LEFT JOIN` to retain unmatched orders; count **version matches** rather than grabbing a single row.

~~~sql
WITH horizon AS (
    SELECT
        TIMESTAMPTZ '2026-12-01 00:00+07' AS from_at,
        TIMESTAMPTZ '2026-12-16 00:00+07' AS to_at
),
matched AS (
    SELECT
        o.order_id, o.tenant_id, o.sku, o.event_at,
        (s.sku IS NOT NULL) AS master_exists,
        COUNT(p.period_id) AS matching_versions,
        STRING_AGG(p.period_id, ', ' ORDER BY p.period_id)
            AS matching_period_ids
    FROM dq_demo_orders AS o
    LEFT JOIN dq_demo_skus AS s
      ON s.tenant_id = o.tenant_id AND s.sku = o.sku
    LEFT JOIN dq_demo_price_periods AS p
      ON p.tenant_id = o.tenant_id
     AND p.sku = o.sku
     AND o.event_at >= p.valid_from
     AND (p.valid_to IS NULL OR o.event_at < p.valid_to)
    GROUP BY o.order_id,o.tenant_id,o.sku,o.event_at,s.sku
),
classified AS (
    SELECT m.*,
        CASE
            WHEN m.event_at IS NULL THEN 'UNKNOWN'
            WHEN m.event_at < h.from_at
              OR m.event_at >= h.to_at THEN 'NOT_APPLICABLE'
            WHEN NOT m.master_exists THEN 'FAIL'
            WHEN m.matching_versions <> 1 THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome,
        CASE
            WHEN m.event_at IS NULL THEN 'EVENT_TIME_MISSING'
            WHEN m.event_at < h.from_at
              OR m.event_at >= h.to_at THEN 'OUTSIDE_HORIZON'
            WHEN NOT m.master_exists THEN 'MISSING_MASTER_KEY'
            WHEN m.matching_versions = 0
                THEN 'EFFECTIVE_REFERENCE_GAP'
            WHEN m.matching_versions > 1
                THEN 'AMBIGUOUS_REFERENCE'
            ELSE 'MATCH'
        END AS reason_code
    FROM matched AS m CROSS JOIN horizon AS h
)
SELECT
    order_id, matching_versions, matching_period_ids,
    outcome, reason_code
FROM classified
ORDER BY order_id;
~~~

Results:

| order_id | matches | period IDs | outcome | reason |
|---|---:|---|---|---|
| Q01 | 1 | P100-A | PASS | MATCH |
| Q02 | 1 | P100-B | PASS | MATCH |
| Q03 | 2 | P100-B, P100-C | FAIL | AMBIGUOUS_REFERENCE |
| Q04 | 0 | NULL | FAIL | EFFECTIVE_REFERENCE_GAP |
| Q05 | 1 | P100-D | PASS | MATCH |
| Q06 | 0 | NULL | FAIL | EFFECTIVE_REFERENCE_GAP |
| Q07 | 1 | P200-C | PASS | MATCH |
| Q08 | 1 | T2-A | PASS | MATCH |
| Q09 | 1 | P200-A | PASS | MATCH |
| Q10 | 0 | NULL | FAIL | MISSING_MASTER_KEY |

**Never use `INNER JOIN`** and compute validity rates over the remaining rows: transactions lacking references vanish, artificially inflating PASS rates. `LEFT JOIN` and `COUNT(p.period_id)` preserve unmatched cases.

### 10.1. Aggregating Proper Numerators, Denominators, and Coverage

Keep the three CTEs `horizon`, `matched`, `classified` above, replacing the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE outcome <> 'NOT_APPLICABLE'
    ) AS attempted_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE reason_code = 'EFFECTIVE_REFERENCE_GAP'
    ) AS gap_events,
    COUNT(*) FILTER (
        WHERE reason_code = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_events,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_MASTER_KEY'
    ) AS missing_master_events,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ), 0), 2
    ) AS exactly_one_match_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL','UNKNOWN')
        ), 0), 2
    ) AS evaluation_coverage_pct
FROM classified;
~~~

Results: **attempted_checks=10**, **passed=6**, **failed=4**, **unknown=0**, **gap_events=2**, **ambiguous_events=1**, **missing_master_events=1**, **exactly_one_match_pct=60.00**, **evaluation_coverage_pct=100.00**.

When `event_at` is missing, the event is recorded as **UNKNOWN**; do not substitute ingest timestamps without policy approval. If the `PASS+FAIL` denominator is 0, the rate is **N/A**; never default to 100%. Events outside the horizon are `NOT_APPLICABLE` and do not enter the denominator.

## 11. PostgreSQL: Preventing Overlaps at Write Time

Post-write detection is necessary, yet you can **prevent overlaps** when a business table allows only **one** effective price per `(tenant_id,sku)` via an **exclusion constraint**.

~~~sql
-- Run on a test database with appropriate permissions.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE dq_demo_price_periods_protected (
    period_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    EXCLUDE USING gist (
        tenant_id WITH =,
        sku WITH =,
        tstzrange(valid_from, valid_to, '[)') WITH &&
    ) DEFERRABLE INITIALLY IMMEDIATE
);
~~~

What the constraint enforces:

- For the same `tenant_id,sku`: two versions **have no non-empty intersection**.
- Two **contiguous** versions are permitted.
- `valid_to=NULL` creates an open upper bound, so no other version for the same key can start inside the open interval.
- You can plan transactions swapping multiple intervals atomically via `DEFERRABLE`, though the final transaction state must still be non-overlapping.

**Do not apply this constraint directly to sample table `dq_demo_price_periods` while P100-B/C still overlap**: existing bad data causes constraint creation to fail. In production, profile, reconcile evidence, and migrate first.

**An overlap-exclusion constraint does not check for gaps.** A `[Dec 01, Dec 04)` and B `[Dec 06, Dec 09)` both satisfy `EXCLUDE`, yet leave a gap `[Dec 04, Dec 06)`. Continuous coverage needs a separate rule based on the expected horizon.

If multiple prices are valid by `price_type`, `channel`, or `region`, add those exact attributes to the business key/exclusion policy. Never expand keys arbitrarily just to make a constraint stop flagging real conflicts.

## 12. Java 17: Scanning Intervals and Checking Transactions

Java should use `Instant` or `OffsetDateTime` to compare **absolute instants**; never compare date strings or subtract 1 second at boundaries. The example below uses **the exact 9 versions and 10 transactions**, scanning intervals per key.

~~~java
import java.time.Instant;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public final class TemporalReferenceCheck {
    record Key(String tenant, String sku) implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int first = tenant.compareTo(other.tenant);
            return first != 0 ? first : sku.compareTo(other.sku);
        }
    }

    record Period(
        String id, Key key, Instant from,
        Instant toExclusive, long priceVnd
    ) {}

    record OrderEvent(
        String id, Key key, Instant eventAt
    ) {}

    record Result(String outcome, String reason, int matches) {}

    static Instant at(int day, String time) {
        return OffsetDateTime.parse(String.format(
            "2026-12-%02dT%s:00+07:00", day, time)).toInstant();
    }

    static Period period(
            String id, String tenant, String sku,
            int fromDay, Integer toDay, long price) {
        return new Period(
            id, new Key(tenant, sku), at(fromDay, "00:00"),
            toDay == null ? null : at(toDay, "00:00"), price);
    }

    static OrderEvent order(
            String id, String tenant, String sku,
            int day, String time) {
        return new OrderEvent(
            id, new Key(tenant, sku), at(day, time));
    }

    static boolean contains(Period p, Instant t) {
        return !t.isBefore(p.from())
            && (p.toExclusive() == null || t.isBefore(p.toExclusive()));
    }

    static Result check(
            OrderEvent o, Set<Key> catalog,
            List<Period> periods, Instant start, Instant end) {
        if (o.eventAt() == null) {
            return new Result("UNKNOWN", "EVENT_TIME_MISSING", 0);
        }
        if (o.eventAt().isBefore(start)
                || !o.eventAt().isBefore(end)) {
            return new Result("NOT_APPLICABLE", "OUTSIDE_HORIZON", 0);
        }
        if (!catalog.contains(o.key())) {
            return new Result("FAIL", "MISSING_MASTER_KEY", 0);
        }
        int n = (int) periods.stream()
            .filter(p -> p.key().equals(o.key()))
            .filter(p -> contains(p, o.eventAt()))
            .count();
        if (n == 0) {
            return new Result("FAIL", "EFFECTIVE_REFERENCE_GAP", 0);
        }
        if (n > 1) {
            return new Result("FAIL", "AMBIGUOUS_REFERENCE", n);
        }
        return new Result("PASS", "MATCH", 1);
    }

    // Check covered region; with nested intervals,
    // cursor is the max(end) seen so far, not the previous row's end.
    static void scanCoverage(
            Key key, List<Period> periods,
            Instant start, Instant end) {
        List<Period> relevant = periods.stream()
            .filter(p -> p.key().equals(key))
            .filter(p -> p.from().isBefore(end))
            .filter(p -> p.toExclusive() == null
                || p.toExclusive().isAfter(start))
            .sorted(Comparator.comparing(Period::from))
            .toList();

        Instant cursor = start;
        for (Period p : relevant) {
            Instant a = p.from().isAfter(start) ? p.from() : start;
            Instant b = p.toExclusive() == null
                || p.toExclusive().isAfter(end)
                ? end : p.toExclusive();

            if (!b.isAfter(a)) continue;

            if (a.isAfter(cursor)) {
                System.out.printf("GAP %s/%s hours=%d%n",
                    key.tenant(), key.sku(),
                    Duration.between(cursor, a).toHours());
            } else if (a.isBefore(cursor)) {
                Instant overlapEnd = b.isBefore(cursor) ? b : cursor;
                if (overlapEnd.isAfter(a)) {
                    System.out.printf("OVERLAP %s/%s hours=%d%n",
                        key.tenant(), key.sku(),
                        Duration.between(a, overlapEnd).toHours());
                }
            }
            if (b.isAfter(cursor)) cursor = b;
        }
        if (cursor.isBefore(end)) {
            System.out.printf("GAP %s/%s hours=%d%n",
                key.tenant(), key.sku(),
                Duration.between(cursor, end).toHours());
        }
    }

    public static void main(String[] args) {
        Instant start = at(1, "00:00");
        Instant end = at(16, "00:00");

        Set<Key> catalog = new TreeSet<>(Set.of(
            new Key("T1","P100"),
            new Key("T1","P200"),
            new Key("T2","P100")
        ));

        List<Period> periods = List.of(
            period("P100-A","T1","P100",1,5,100000),
            period("P100-B","T1","P100",5,10,110000),
            period("P100-C","T1","P100",9,12,120000),
            period("P100-D","T1","P100",14,null,130000),

            period("P200-A","T1","P200",1,4,200000),
            period("P200-B","T1","P200",6,9,210000),
            period("P200-C","T1","P200",9,11,220000),
            period("P200-D","T1","P200",11,null,230000),

            period("T2-A","T2","P100",1,null,300000)
        );

        List<OrderEvent> events = List.of(
            order("Q01","T1","P100",4,"12:00"),
            order("Q02","T1","P100",5,"00:00"),
            order("Q03","T1","P100",9,"12:00"),
            order("Q04","T1","P100",13,"12:00"),
            order("Q05","T1","P100",14,"00:00"),
            order("Q06","T1","P200",5,"12:00"),
            order("Q07","T1","P200",9,"00:00"),
            order("Q08","T2","P100",9,"12:00"),
            order("Q09","T1","P200",1,"00:00"),
            order("Q10","T1","P999",9,"12:00")
        );

        for (Key key : catalog) {
            scanCoverage(key, periods, start, end);
        }

        int passed = 0, failed = 0, unknown = 0;
        for (OrderEvent o : events) {
            Result r = check(o, catalog, periods, start, end);
            System.out.printf("%s matches=%d %s %s%n",
                o.id(), r.matches(), r.outcome(), r.reason());
            switch (r.outcome()) {
                case "PASS" -> passed++;
                case "FAIL" -> failed++;
                case "UNKNOWN" -> unknown++;
                default -> { } // NOT_APPLICABLE
            }
        }
        System.out.printf("pass=%d fail=%d unknown=%d%n",
            passed, failed, unknown);
    }
}
~~~

Expected output:

~~~text
OVERLAP T1/P100 hours=24
GAP T1/P100 hours=48
GAP T1/P200 hours=48
Q01 matches=1 PASS MATCH
Q02 matches=1 PASS MATCH
Q03 matches=2 FAIL AMBIGUOUS_REFERENCE
Q04 matches=0 FAIL EFFECTIVE_REFERENCE_GAP
Q05 matches=1 PASS MATCH
Q06 matches=0 FAIL EFFECTIVE_REFERENCE_GAP
Q07 matches=1 PASS MATCH
Q08 matches=1 PASS MATCH
Q09 matches=1 PASS MATCH
Q10 matches=0 FAIL MISSING_MASTER_KEY
pass=6 fail=4 unknown=0
~~~

Limitations:

- The code assumes valid intervals and a complete catalog per contract. Production must block `from=NULL`, `end<=from`, bad keys, and timestamp parse errors.
- `scanCoverage` reports overlaps relative to **the covered timeline**, not aiming to enumerate all **pairwise overlap evidence pairs**. Use a pairwise check like the SQL in Section 8 when a pair list is needed.
- `Duration.toHours()` truncates to whole hours; if minutes/seconds exist, use units or rounding that preserves precision.
- Real sources require **snapshot/as-of** and versioning workflows so records are not classified over data changing mid-check.
- If business rules permit multiple prices, update the grain/selection policy rather than forcing every transaction onto one price record.

## 13. Real-World Scenarios Prone to Skew

### 13.1. Leading and Trailing Gaps

If a product only launches on Dec 05, `[Dec 01, Dec 05)` needs no price under a launch-date policy. The contract must set **`required_from=launched_at`**, rather than forcing a blanket Dec 01 horizon.

Conversely, if an SKU was active from Dec 01 yet its first price starts Dec 05, that is a **leading gap**. If a price expires Dec 12 while rules require through Dec 16, that is a **trailing gap**. Never silently flip `valid_to` to NULL to hide the issue.

### 13.2. Nested Intervals

A `[Dec 01, Dec 16)`, B `[Dec 04, Dec 06)`, C `[Dec 08, Dec 10)`: **zero gaps** in the horizon because A covers the entire span. Yet **A/B and A/C overlap**. Using `LAG(end)` from B when checking C would falsely report a gap `[Dec 06, Dec 08)`; tracking **running MAX(end) over preceding history** avoids this bug.

### 13.3. Retroactive Effective Corrections

A price list may be amended on Dec 11 with `valid_from=Dec 09`, affecting Dec 09–10 transactions. If only a current table is stored, rerunning a report finalized on Dec 10 references **different data than what was used at close**.

Distinguish:

- **Valid time:** when the price is declared effective in business terms.
- **System/transaction time:** when the version/correction was actually recorded.
- **Evaluated at:** the snapshot observed by DATA_QUALITY rules upon concluding.

Store `reference_version`, `committed_at`, `snapshot_id`, `rule_version`, and `result_version`. If an approved correction alters published figures, issue a **RESTATED** edition with evidence rather than quietly editing old conclusions.

### 13.4. Conflicting Price Sources and Late Arrivals

One source can copy prices from another; two identical prices do not prove both are accurate. When an authoritative source sends revisions with overlapping effective history, reconcile supporting documents and **SUPERSEDES/REVOKED** relationships. Never pick whichever price happens to match the order just to boost KPIs.

Late-arriving events or prices can create **temporary** gaps prior to backfill. Therefore:

- Mark **PROVISIONAL** until manifests/checkpoints/watermarks and waiting deadlines complete.
- Finalize **FINAL** only under the source's completion contract.
- If late events arrive after finalization, recompute and store **`result_version/RESTATED`**.
- Separately measure event/version **timeliness** and historical **completeness**; do not immediately treat every gap as proof of permanent data loss.

### 13.5. NULL, Sentinels, and Effective Time

Some sources use `9999-12-31` as an "infinite" end date. Normalizing it to NULL requires a versioned contract and timezone safeguards. If NULL means **expiration date not yet determined**, temporal joins beyond an approved horizon may be **UNKNOWN**, not PASS.

Time spans evaluated in UTC, local time, and **business date** can yield different results if sources define them inconsistently. Lock down timezones in the parsing layer; never add/subtract offsets ad hoc assuming data came from the same region.

## 14. Separating Metrics to Monitor Root Causes Accurately

| Metric | Formula | Meaning |
|---|---|---|
| **Overlap pair count** | Same-key interval pairs with non-empty intersection | Number of interval conflicts |
| **Overlap-affected key rate** | Keys with at least one overlap / eligible keys | Share of keys affected |
| **Required gap segment count** | Uncovered segments within required horizon | Degree of historical fragmentation |
| **Gap-duration per key** | Total gap duration after clipping/interval union | Missing duration per key |
| **Exactly-one temporal match rate** | PASS events / (PASS + FAIL events) | Share of transactions with strictly one effective parent |
| **Temporal evaluation coverage** | (PASS+FAIL) / (PASS+FAIL+UNKNOWN) | Extent of sufficient information to score |
| **Missing master count** | Events lacking parent key | Catalog defect, distinct from gap defects |
| **Gap-affected event count** | Events with master yet no effective reference | Blast radius of gap segments |
| **Ambiguous event count** | Events matching multiple prices when policy requires one | Risk of picking wrong price |
| **Invalid interval count** | Empty/inverted/missing-bound intervals | Version-layer validity defects |
| **Retroactive correction count** | Historical edits with valid time before commit time | Risk of altering finalized reports |

In the example, there is **1 overlap pair** and **1 ambiguous event Q03**; **2 gaps**, **2 events** falling in gaps. A few-minute overlap coinciding with thousands of transactions carries higher risk than a multi-day overlap with zero transactions.

Dashboards must disclose **denominators, time range, timezone, dataset, snapshot, rule version, and error type**. Never report 100% PASS on the scored group when most events lack `event_at`; report **coverage**.

### 14.1. Alerting Recommendations

- **CRITICAL:** a financial transaction has two concurrently authoritative prices/terms with no selection rule.
- **HIGH:** a mandatory gap exists on an active SKU and transactions already occurred without a price match.
- **WARNING:** overlap/gap newly detected in a PROVISIONAL period or late source awaiting SLA.
- **UNKNOWN:** missing event time, snapshot, or evidence to score.

Thresholds and actions must be approved by the business owner rather than defaulting to blocking the entire pipeline on every overlap.

## 15. Metadata, Evidence, and `reason_code`

Persist reproducible check outcomes per key and event:

| Group | Illustrative Fields |
|---|---|
| Identity | `finding_id`, `run_id`, `tenant_id`, `sku`, `order_id/event_id` |
| Interval | `valid_from`, `valid_to`, `gap_from/to`, `overlap_from/to` |
| Source | `period_id`, `source_system`, `reference_ids`, `lineage_ref` |
| Contract | `coverage_policy`, `required_from/to`, `rule_id/version`, `price_type` |
| Time | `event_at`, `ingested_at`, `evaluated_at`, `snapshot_id`, `timezone` |
| Result | `matching_versions`, `outcome`, `reason_code`, `gap_seconds` |
| Handling | `owner`, `review_status`, `approved_by`, `result_version` |

Suggested reason codes:

- `INVALID_INTERVAL`: end <= start or timestamp parse failure.
- `OVERLAPPING_EFFECTIVE_PERIODS`: two intervals overlap.
- `REQUIRED_COVERAGE_GAP`: missing interval inside mandatory horizon.
- `EFFECTIVE_REFERENCE_GAP`: event lacks a valid reference version.
- `AMBIGUOUS_REFERENCE`: event matches more than one version when disallowed.
- `MISSING_MASTER_KEY`: parent code absent from catalog.
- `EVENT_TIME_MISSING`: event lacks lookup timestamp.
- `OUTSIDE_HORIZON`: event outside applicability scope.
- `REFERENCE_SNAPSHOT_UNAVAILABLE`: history unavailable to reproduce conclusion.

Never log raw sensitive customer information just to record a finding; use hashes, IDs, and access-controlled evidence references.

## 16. Remediation Workflow on Anomaly Detection

~~~mermaid
flowchart TD
    A["Raw effective versions + expected catalog"] --> B["Check keys, timestamps, and grain"]
    B --> C{"Valid interval?"}
    C -- "No" --> X["Quarantine INVALID_INTERVAL"]
    C -- "Yes" --> D["Clip to horizon and group by key"]
    D --> E["Detect overlaps and gaps"]
    E --> F["Temporal join by event_at"]
    F --> G{"Valid version count"}
    G -- "0" --> H["MISSING_MASTER / EFFECTIVE_GAP"]
    G -- ">1" --> I["AMBIGUOUS_REFERENCE / REVIEW"]
    G -- "1" --> J["PASS"]
    X --> K["Record finding and evidence"]
    H --> K
    I --> K
    J --> K
    K --> L["Owner verifies and applies versioned fix"]
    L --> M["Downstream reconciliation, backfill, monitoring"]
~~~

Handling steps:

1. **Confirm grain and policy**: one price per SKU or multiple by channel? Is continuity truly mandatory?
2. **Validate intervals**: interval bounds, timezones, and half-open boundaries; ensure data was decoded/parsed properly.
3. **Verify authoritative source**: approvals, versions, supersession links, and reason for retroactive corrections.
4. **Hold sensitive impacts** if temporal joins return 0 or >1 in flows requiring strictly one reference.
5. **Never pick MIN/MAX prices or extend end bounds to fill gaps** without evidence.
6. **Apply approved fixes**, create a correction version, and preserve raw/source evidence and audit trails.
7. **Identify affected orders**, recompute metrics and reports that used old prices if needed.
8. **Publish new versioned results**, retaining old snapshots and findings for reproducibility.
9. **Prevent recurrence** via overlap constraints, gap monitoring, and boundary tests.

## 17. Common Design Mistakes

| Wrong Practice | Why It Is Wrong | Alternative |
|---|---|---|
| `BETWEEN from AND to` on contiguous intervals | Closed bounds match an event to two rows | Use `[)` intervals |
| Assuming `valid_to=NULL` means expired | May denote an open upper bound | Explicitly verified NULL policy |
| Using only `LAG(end)` to detect gaps | Emits false gaps for nested intervals | Running MAX end |
| Checking only adjacent rows for overlaps | Misses non-adjacent overlapping pairs | Self-join with `&&` |
| Deriving horizon from observed data | Hides leading and trailing gaps | Expected coverage from contract |
| Joining on SKU alone | Mixes tenants/price types | Full business key |
| Using `INNER JOIN` for temporal FKs | Drops unmatched rows | `LEFT JOIN` and COUNT matches |
| Using `LIMIT 1` on ambiguous references | Hides conflicts, risks wrong price | Flag AMBIGUOUS and review |
| Treating every gap as a defect | May be `SPARSE_ALLOWED` | Define continuity policy |
| Auto-filling gaps with old prices | Risks creating inaccurate data | Authoritative owner approval |
| Using current version to amend past conclusions | Breaks reproducibility | Snapshot/as-of, bitemporal |
| Using only standard UNIQUE or FK | Unaware of time intervals | `EXCLUDE` + coverage/temporal join |

## 18. Hands-On Exercises

A warranty platform stores terms versions by `(tenant_id,plan_id)`. Within **[Dec 01, Dec 16)**, each active plan must have **strictly one effective version at every instant**, using **half-open** intervals in UTC+07.

| Version | Tenant/Plan | Effective Interval |
|---|---|---|
| A1 | T1/C1 | `[Dec 01, Dec 04)` |
| A2 | T1/C1 | `[Dec 04, Dec 07)` |
| A3 | T1/C1 | `[Dec 06, Dec 08)` |
| A4 | T1/C1 | `[Dec 10, +∞)` |
| B1 | T1/C2 | `[Dec 01, Dec 03)` |
| B2 | T1/C2 | `[Dec 05, Dec 09)` |
| B3 | T1/C2 | `[Dec 09, +∞)` |

Catalog has two plans T1/C1 and T1/C2. Consider events:

| Event | Tenant/Plan | event_at |
|---|---|---|
| S1 | T1/C1 | Dec 04 00:00 |
| S2 | T1/C1 | Dec 06 12:00 |
| S3 | T1/C1 | Dec 09 12:00 |
| S4 | T1/C2 | Dec 04 12:00 |
| S5 | T1/C2 | Dec 09 00:00 |
| S6 | T2/C1 | Dec 06 12:00 |
| S7 | T1/C1 | NULL |
| S8 | T1/C1 | Dec 17 00:00 |

**Prompts**

1. Identify overlapping interval pairs, intersections, and durations in hours.
2. Find all gaps within the two plans' horizon.
3. Score S1–S8 as PASS, FAIL, UNKNOWN, or NOT_APPLICABLE; state reasons.
4. Calculate **verified pass rate** (PASS / PASS+FAIL) and **evaluation coverage** (PASS+FAIL / PASS+FAIL+UNKNOWN).
5. Why do S1 and S5 at exact boundaries still match only one version?
6. Sketch the SQL logic to detect overlaps/gaps and explain why `LAG(end)` can yield wrong conclusions.
7. If C2 has a `SPARSE_ALLOWED` policy, is the gap still a defect in the terms table?
8. If A3 arrives on Dec 12 yet is retroactively effective from Dec 06, how should a report finalized on Dec 10 handle it?
9. Why cannot S7 immediately be concluded as `EFFECTIVE_REFERENCE_GAP`?

### Suggested Answers

1. **A2/A3 overlap `[Dec 06, Dec 07)`**, duration **24 hours**. A1/A2 and B2/B3 are **contiguous** pairs.
2. **T1/C1 gap `[Dec 08, Dec 10)` = 48 hours**; **T1/C2 gap `[Dec 03, Dec 05)` = 48 hours**. No leading/trailing horizon gaps.
3. **S1 PASS** (A2); **S2 FAIL AMBIGUOUS_REFERENCE** (A2 and A3); **S3 FAIL EFFECTIVE_REFERENCE_GAP**; **S4 FAIL EFFECTIVE_REFERENCE_GAP**; **S5 PASS** (B3); **S6 FAIL MISSING_MASTER_KEY**; **S7 UNKNOWN EVENT_TIME_MISSING**; **S8 NOT_APPLICABLE OUTSIDE_HORIZON**.
4. **2 PASS, 4 FAIL, 1 UNKNOWN**, and 1 NOT_APPLICABLE; pass rate **2/6 = 33.33%**; evaluation coverage **6/7 ≈ 85.71%**.
5. Because the prior version **excludes its end instant** while the next version **includes its start instant**. `[)` makes boundaries unambiguous.
6. Overlap: same-key self-join with `tstzrange(...,'[)') && tstzrange(...,'[)')`. Gap: clip to horizon, sort by start, use running MAX of preceding ends; `LAG(end)` forgets a long interval enclosing shorter ones.
7. No, if policy permits empty intervals. Still, S4 occurring when no terms exist must be handled separately: it may not be eligible for sale or require another business rule, **not automatically PASS**.
8. Preserve the finalized snapshot/as-of, store the retroactive correction version, reconcile affected transactions, and publish **RESTATED** if approved.
9. Unknown `event_at` prevents determining which version applies; this is a timestamp completeness/validity defect, while the temporal check is UNKNOWN.

## 19. Key Takeaways

- **`[valid_from,valid_to)`** prevents contiguous versions from overlapping at boundaries.
- **Overlaps** are concurrently effective intervals; **gaps** are uncovered segments within the **required horizon**.
- **Horizon, grain, keys, and continuity policy** must precede defect calculation; never infer expectations from observed data.
- Detect **all overlapping pairs** with `tstzrange` and `&&`; detect **gaps** with running maximum after clipping intervals.
- An event must match the contracted reference count at `event_at`; in this lesson, **strictly one**.
- PostgreSQL `EXCLUDE` can **prevent overlaps** yet does not guarantee **zero gaps**.
- Report PASS/FAIL/UNKNOWN/N/A, `reason_code`, coverage, snapshot, and version; never backfill gaps or pick one reference arbitrarily.

In **DATA_QUALITY**, checking overlapping intervals and effective coverage gaps protects references for **the right object, right version, and right business timestamp**. Combining data profiling, SQL/Java, database constraints, retroactive correction policies, and auditable monitoring safeguards **completeness, validity, accuracy, consistency, uniqueness, and timeliness** across pipelines.

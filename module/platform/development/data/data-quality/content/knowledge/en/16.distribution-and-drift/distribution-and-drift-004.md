# Detecting New Values, Disappeared Values, and Diversity Changes

Last week an order source had delivery statuses `STANDARD`, `EXPRESS`, and `PICKUP`. This week `PICKUP` no longer appears, while the system records `LOCKER`. This could be a **new delivery feature**, a **code rename**, or a pipeline bug dropping a data slice. If you only check the distinct code count, you still see **three codes each week** and miss the change. If you treat every new code as an error, you might block a completely valid business change.

This lesson belongs to the **Distribution and Drift** chapter of the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than checking data types alone. Learners practice data profiling, rules and metrics, anomaly detection, defective-record handling, pipeline monitoring, and quality control using **SQL/PostgreSQL and Java**. The content below focuses on three often-conflated measurements: **new values**, **disappeared values**, and **distribution diversity**.

> **Core idea:** A "new" value only means **not yet seen in the defined reference set**; a "disappeared" value only means **not observed in the current period**. Neither proves bad data on its own. Diversity also depends on **value shares**, not just the number of distinct values.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish changes in the **set of observed values** (*support change*), changes in **frequency distribution**, and changes in **count/diversity of value types**.
2. Define grain, source scope, analysis groups, time windows, and normalization versions before comparing two distributions.
3. Compute **new-value share**, **disappeared-value share**, **Jaccard similarity**, **Shannon entropy**, **effective number of categories**, **HHI/Simpson**, and **total variation distance**.
4. Explain why a **constant distinct count** can still hide major shifts, and why an increased distinct count may simply result from larger sample volume.
5. Distinguish **disallowed values under a closed catalog** from **valid new values**, blank data, mapping bugs, and **unobserved rare values**.
6. Design baselines and quality gates accounting for **manifests, watermarks, NULLs, sample size, seasonality, and taxonomy versions**.
7. Write PostgreSQL queries to check readiness, find appeared/disappeared types, and compute shares and diversity.
8. Use Java 17+ to compute metrics from frequency tables without turning missing data into a valid distribution.
9. Design metrics, alerts, investigation workflows, and solved exercises without mutating source data.

## 2. Three distinct phenomena

Suppose the normalized value sets of a `delivery_method` column in the baseline and current periods are:

\[
V_B=\{A,B,C\},\qquad V_C=\{A,B,D\}
\]

Then:

| Phenomenon | Definition on example | Result |
|---|---|---|
| **New values vs. baseline** | `V_C \ V_B` | `{D}` |
| **No longer observed values** | `V_B \ V_C` | `{C}` |
| **Retained values** | `V_B ∩ V_C` | `{A,B}` |
| **Distinct value count** | `|V_B|`, `|V_C|` | Both equal **3** |
| **Frequency shift** | `p_C(v) − p_B(v)` over the union of all values | Requires row counts per value |

`COUNT(DISTINCT delivery_method)` only sees **3 → 3**, completely missing that `C` vanished and `D` appeared.

### 2.1. "New" is a relative concept

A label may be:

- **New in the current period** yet seen six months ago.
- New in tenant A yet familiar in tenant B.
- New for the `WEB` source yet long permitted for `PARTNER`.
- New in **character string** yet not new in **meaning**, because `PICK_UP` changed to `PICKUP`.
- New in the **observed** value set, yet present all along in the **allowed** code catalog.

Therefore, each metric must declare: `baseline_start/end`, `current_start/end`, `tenant_id`, `source_system`, `column_name`, `normalizer_version`, and catalog policy.

### 2.2. "Disappeared" does not equal "deleted"

Value `C` not appearing in 100 current rows can occur because:

1. Service C was retired as planned.
2. Source C generated no transactions in the period.
3. C's frequency is so low it happened not to be sampled.
4. C's file/partition has not arrived or was lost.
5. A transformation bug mapped C into D.
6. The current scope differs from baseline, e.g., covering only one region.

**Never mark `INVALID` or delete code C simply because current count = 0.** Check baseline support, snapshot completeness, data volume, and source evidence.

### 2.3. Diversity has multiple dimensions

- **Richness/distinct count:** how many distinct values exist?
- **Evenness:** are shares balanced across values?
- **Entropy/effective diversity:** a measure combining category count and evenness.
- **Concentration:** is the distribution concentrated in a few types?
- **Support overlap:** how much of the value sets do the two periods share?

Different questions require **different metrics**. Never name them all `diversity_score` without defining the formula.

## 3. Worked example: same three types, clear distribution shift

Both periods have **100 finalized rows** and the same column definition:

| Value | Baseline: rows | Baseline: share | Current: rows | Current: share |
|---|---:|---:|---:|---:|
| `A` | 60 | 60% | 40 | 40% |
| `B` | 30 | 30% | 40 | 40% |
| `C` | 10 | 10% | 0 | 0% |
| `D` | 0 | 0% | 20 | 20% |
| **Total** | **100** | **100%** | **100** | **100%** |

Initial observations:

- New value: **D**, accounting for **20% of current rows**.
- Disappeared value: **C**, previously accounting for **10% of baseline rows**.
- Retained values: **A, B**.
- Distinct count: **3 → 3**, unchanged.
- Share of A: **60% → 40%**, down **20 percentage points**.
- Share of B: **30% → 40%**, up **10 percentage points**.

These shifts are not fully visible from `COUNT(DISTINCT)` or a simple code-catalog check.

### 3.1. New-value share and disappeared-value share

\[
\text{new-row-share}
=\frac{\sum_{v\in V_C\setminus V_B} n_C(v)}
       {\sum_{v\in V_C}n_C(v)}
\]

\[
\text{disappeared-prior-share}
=\frac{\sum_{v\in V_B\setminus V_C}n_B(v)}
       {\sum_{v\in V_B}n_B(v)}
\]

In the example:

```text
new-row-share           = 20 / 100 = 20%
disappeared-prior-share = 10 / 100 = 10%
```

**Do not arbitrarily use the same denominator for both metrics:** new share uses the **current set**; disappeared prior share reflects the **past presence** of values no longer seen. For columns allowing NULLs, specify that both metrics use **total rows with valid categorized values**, and measure NULL separately.

### 3.2. Jaccard similarity of value sets

\[
J(V_B,V_C)=\frac{|V_B\cap V_C|}{|V_B\cup V_C|}
\]

Here `|intersection|=2`, `|union|=4`:

\[
J=\frac24=0.5
\]

Jaccard **ignores frequencies**: whether D has one row or one million rows, Jaccard remains 0.5 as long as the observed value sets stay the same. This is a strength when tracking **label turnover**, and a limitation when tracking **volume shifts**.

### 3.3. Total variation distance (TVD)

Over the **union of values** across both periods, let `p_B(v)` and `p_C(v)` be the shares:

\[
TV=\frac12\sum_{v\in V_B\cup V_C}|p_B(v)-p_C(v)|
\]

For A, B, C, D:

```text
A: |0.60 - 0.40| = 0.20
B: |0.30 - 0.40| = 0.10
C: |0.10 - 0.00| = 0.10
D: |0.00 - 0.20| = 0.20

TVD = (0.20 + 0.10 + 0.10 + 0.20)/2 = 0.30
```

TVD lies in `[0,1]` for two probability distributions on the same domain. It measures **the total shift across all shares**, including changes within persisting values. `TV=0.30` does not automatically mean "30% of records are wrong" or "30% of customers switched types": it is the distance between **two aggregate distributions**.

## 4. Diversity: entropy, effective categories, and concentration

### 4.1. Shannon entropy

For `k` categories with positive shares `p_1,...,p_k`:

\[
H=-\sum_{i=1}^{k} p_i\ln(p_i)
\]

Using natural log, entropy is measured in **nats**. By the limit convention `0\ln 0=0`, categories with zero share **do not enter the sum**; never evaluate `LN(0)` directly.

In the example:

```text
Baseline:
  H_B = -(0.6 ln 0.6 + 0.3 ln 0.3 + 0.1 ln 0.1)
      ≈ 0.897946 nats

Current:
  H_C = -(0.4 ln 0.4 + 0.4 ln 0.4 + 0.2 ln 0.2)
      ≈ 1.054920 nats

Change: ΔH = H_C - H_B ≈ +0.156974 nats.
```

Even though the type count remained **3**, entropy **increased** because current shares are more balanced. A `ΔH` alert needs thresholds calibrated to **policy and sample size**, never treating a positive delta as proof of an error.

### 4.2. Effective number of categories

Definition:

\[
N_{\mathrm{eff}}=e^H
\]

Approximate results:

- Baseline: `e^0.897946 ≈ 2.455` effective categories.
- Current: `e^1.054920 ≈ 2.872` effective categories.

This expresses entropy on the scale of **equivalent equally-weighted categories**. It is **not the actual category count**: distinct count in both periods is still 3.

### 4.3. Herfindahl–Hirschman Index (HHI) and Simpson diversity

\[
HHI=\sum_{i=1}^k p_i^2
\qquad\text{and}\qquad
D_{\mathrm{Simpson}}=1-HHI
\]

In the example:

```text
HHI_B = 0.60² + 0.30² + 0.10² = 0.46
HHI_C = 0.40² + 0.40² + 0.20² = 0.36

Simpson_B = 1 - 0.46 = 0.54
Simpson_C = 1 - 0.36 = 0.64
```

Lower HHI means **lower concentration**; higher Simpson means **higher diversity** under this definition. They offer a different perspective from richness and Jaccard.

### 4.4. When to use which metric?

| Metric | Best for asking | Limitations |
|---|---|---|
| Distinct count | How many different values exist? | Ignores distribution; sensitive to sample size |
| New-value count/share | Which types are new vs. baseline? How many rows do they affect? | Does not say whether new types are valid |
| Disappeared count/prior share | Which types vanished? How significant were they before? | Absence may be due to sampling alone |
| Jaccard | Did the set of values change substantially? | Ignores shares |
| TVD | How far did the overall frequency distribution shift? | Does not explain cause or confidence |
| Entropy / effective categories | Is the distribution even or concentrated in a few types? | Can shift with sample size and category structure |
| HHI / Simpson | Concentration or dominance diversity? | Does not identify which types appeared or vanished |

**Never substitute one metric for another just because both are called "drift".** They answer different questions.

## 5. Sample size and rare values: "disappearing" can be random

Suppose category `RARE` has a true occurrence probability of `p=1%`, with each event sampled independently from a stable distribution. The probability of **not seeing it once** in `n` observations is:

\[
P(\text{not seeing RARE})=(1-p)^n
\]

- For `n=50`: `(0.99)^50 ≈ 0.605`, or about **60.5%**.
- For `n=500`: `(0.99)^500 ≈ 0.00657`, or about **0.66%**.

The same disappeared value provides very different evidence of change at **n=50** vs. **n=500**. The formula is illustrative under **assumptions of independent observations and constant probability**. Real data has customer clustering, seasonality, missing records, and estimated baseline `p`—never treat those numbers automatically as formal p-values.

### 5.1. Setting conditions by prevalence

You can separate:

- **Contractually required values / closed catalog:** if a finalized period must contain a type, its absence is a **business-rule breach**, regardless of rarity.
- **Types with strong baseline support:** total disappearance can be prioritized for investigation.
- **Rare types:** absence in one period may require confirmation over multiple consecutive periods or a lower-severity alert.
- **Seasonally active valid types:** must be compared against the appropriate calendar, not blindly across mismatched seasons.

Thresholds like **min_baseline_count=20**, **min_baseline_share=2%**, and absence across **two consecutive full periods** can be configured for a source; they are **not universal thresholds for all datasets**. If a code is contractually required in every period, apply a hard rule instead.

### 5.2. Distinct count depends on row volume

In data with many rare values, as row count grows from 1,000 to 100,000, the chance of observing more rare labels grows **even when the underlying distribution is unchanged**. A rising `distinct_count` does not automatically prove taxonomy expansion.

Report concurrently:

- `non_null_rows` and total raw rows.
- Distinct count over the **entire set** or over a **fixed-design sample**.
- Top-k share, tail mass, and singleton rate (types appearing exactly once).
- Entropy/HHI and uncertainty bounds when estimated.
- Counting algorithm version: **exact count** vs. approximate method (e.g., HyperLogLog) and its error bounds.

When you must confirm whether **a forbidden code appeared**, use an exact catalog check; **never use approximate distinct counts** to gate data publication.

## 6. Grain, scope, and normalization: prerequisites for fair comparison

Choose an example grain:

```text
One row    = one accepted event at the source.
Key        = (snapshot_id, tenant_id, source_system, event_id)
Category   = delivery_method_canonical
Comparison = baseline snapshot B vs current snapshot C
Scope      = same tenant, source, event type, cohort, and finalization rules
```

An event retried twice must be handled **uniquely/idempotently** before counting. If baseline counts **orders** while current counts **line items** or **status events**, distributions can differ even when business activity is unchanged.

### 6.1. Normalization rules must be versioned

Suppose a source changes strings:

```text
PICK_UP    → PICKUP
EXP_SHIP   → EXPRESS
NULL       → stays NULL/UNCLASSIFIED
```

If baseline used `PICK_UP` and current uses `PICKUP`, raw-string comparison reports **one disappeared type and one new type** even though both share the same meaning. Conversely, collapsing two genuinely distinct codes into one canonical code can **hide quality changes**.

Manage:

1. `source_code` and `canonical_code`.
2. `mapping_version` and effective interval `valid_from/valid_to`.
3. Catalog owner and approval evidence/authority.
4. Rules for blanks, whitespace, letter case, and Unicode.
5. **Open** catalogs (new codes permitted) vs. **closed** catalogs (unlisted codes are errors).
6. Ability to **normalize both B and C under the same comparison version**.

Never mutate raw values and erase evidence of source changes. Data pipelines must retain **raw → canonical → metric** with lineage.

### 6.2. Do not conflate NULL, empty strings, and UNKNOWN codes

| Value | Possible situation | How to measure |
|---|---|---|
| `NULL` | Missing information or unpopulated column | Dedicated completeness/unknown metric |
| Empty string `''` | Format error or blank after trimming | Classify prior to distribution |
| `UNKNOWN` as a defined business code | Source confirms an explicit "undetermined" state | Can be a meaningful category if contract permits |
| `OTHER` | Tail-bucketing category | Must document grouping logic and tail share |
| Value outside closed catalog | Validity/catalog error | Hard rule, not merely a novelty alert |

If a pipeline converts every `NULL` into the string `UNKNOWN`, distinct count and entropy can change while **true completeness drops**. Store `null_rate` separately and include `UNKNOWN` in the distribution only when it is a **contractually recognized meaningful value**.

## 7. Time-based baselines: never compare arbitrary datasets

A baseline can be:

- **Prior period:** week D−1 vs. week D, suited to steady sources.
- **Rolling window:** pooling four or eight finalized weeks preceding current.
- **Seasonally matched:** same day of week, same season, same promo cycle.
- **Finalized reference population:** standard catalog/source set approved by the domain owner.
- **Per-segment baseline:** separate distribution per tenant, source, channel, or product category when volume permits.

**Never include the current records under test inside the baseline** and call it stability. For rolling baselines, use a `[start,end)` window ending **before** the current window; store `baseline_snapshot_id` and cutoff version.

### 7.1. Changes that are not data errors

- Launch of an approved new delivery code.
- Planned retirement of a sales channel or product.
- Promotion shifting volume toward one group.
- Customer mix migrating from web to app.
- Holidays or geographic shifts in transaction mix.
- Intentional scope narrowing by the data owner.

These changes may still represent **notable drift**, yet are classified as **BUSINESS_CHANGE** rather than automatically labeled `DATA_ERROR`.

### 7.2. Changes likely caused by the pipeline

- Dropped partition or source connector failure.
- New mapping accidentally translating `PICKUP` into `LOCKER`.
- Case-sensitivity bug spawning fake new codes.
- Retries/CDC duplicating certain events and inflating their code shares.
- New field increasing `NULL` rate while the non-null distribution looks normal.
- Changing denominator/unit definition from event to order.
- Unfinalized current data compared against a finalized baseline, making low-volume types appear late.

Therefore, before anomaly scoring, enforce a **completeness, correctness, and scope-parity gate**. If the gate fails, return `NOT_COMPARABLE` or `UNKNOWN` instead of feeding an unsubstantiated distribution distance into decisions.

## 8. Data contract for monitoring values and distributions

Example for `delivery_method_canonical`:

| Contract field | Illustrative value |
|---|---|
| `metric_id` | `orders.delivery_method_distribution` |
| `grain` | One accepted event, unique by `(snapshot,tenant,source,event_id)` |
| `scope` | `tenant=T1, source=WEB, event_type=ORDER_CREATED` |
| `baseline` | Finalized prior-week snapshot |
| `current` | Finalized current-week snapshot |
| `category_mapping_version` | `delivery-codes-v3`, applied to both |
| `denominator` | Events with valid canonical category, excluding NULL |
| `null_policy` | Measure missing category and its delta separately |
| `manifest_policy` | Row count and watermark match source |
| `allowlist` | Versioned catalog effective as of business date |
| `new_value_policy` | Valid new code: WARN/REVIEW; forbidden code: BLOCK |
| `disappearance_policy` | Considers baseline support, mandatory status, and consecutive periods |
| `diversity_metrics` | Distinct, H, exp(H), HHI, TVD, Jaccard |
| `rule_version` | `dist-v1.0` |
| `as_of` | Fixed evaluation checkpoint stored with run |
| `owner` | Source and consumer data stewards |

**Never treat illustrative threshold figures as industry standards.** A 10% rate of new codes can be normal in open user tags, yet critical in a country column for a domestic-only market.

## 9. PostgreSQL: storing snapshots and manifests

Examples target **PostgreSQL 15+**. Assume event data is classified and deduplicated at the proper grain; the schema below stores both raw and canonical categories.

```sql
CREATE TABLE dq_category_snapshot_manifest (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_rows BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ,
    category_mapping_version TEXT NOT NULL,
    source_contract_version TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, source_system),
    CHECK (window_end > window_start),
    CHECK (expected_rows >= 0),
    CHECK (NOT is_closed OR closed_at IS NOT NULL)
);

CREATE TABLE dq_category_observation (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    category_raw TEXT,
    category_norm TEXT,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (snapshot_id, tenant_id, source_system)
        REFERENCES dq_category_snapshot_manifest(
            snapshot_id, tenant_id, source_system
        )
);
```

Here `expected_rows` is the count of events **expected in scope after documented exclusion rules in the source contract**, including events with `NULL` category. If the manifest counts raw records while the observation table stores only accepted events, both sides have different denominators and reconciliation queries will misreport.

Other production conditions:

- Snapshots must be **finalized immutably**, or carry full versioning/time travel.
- `event_id` is unique per source contract; if the source does not guarantee unique IDs, establish a **justified alternate key**, rather than relying on per-retry row numbers.
- `category_norm` is produced by a versioned normalizer and validated against the catalog; do not improvise `BTRIM(category_raw)` during analysis.
- All `[window_start,window_end)` windows must use explicit timezones/instants so compared weeks do not differ in day counts.
- `is_closed=TRUE` is only an operational signal; still reconcile **source row counts, source status, watermarks, and completeness**, rather than trusting a single flag.

### 9.1. An important point on scope

Two snapshots should only be compared when:

```text
tenant_id, source_system, event_type are compatible
business scope / population definition are compatible
canonical category mapping shares version or is translated
both manifests are closed and verified
window length/cadence and seasonality are comparable
no events were lost in the pipeline
```

If source A has 100 rows in baseline and source B has 100 rows in current, equal numbers **do not establish comparability**. Scope must match per contract.

## 10. PostgreSQL: preflight before measuring drift

For example, `$1` = baseline snapshot ID, `$2` = current snapshot ID, `$3` = tenant, `$4` = source. The query below checks grain and readiness signals:

```sql
SELECT
    m.snapshot_id,
    m.tenant_id,
    m.source_system,
    m.window_start,
    m.window_end,
    m.category_mapping_version,
    m.source_contract_version,
    m.is_closed,
    m.expected_rows,
    COUNT(o.event_id) AS observed_rows,
    COUNT(o.event_id) FILTER (
        WHERE o.category_norm IS NULL
           OR BTRIM(o.category_norm) = ''
    ) AS null_or_blank_category_rows,
    COUNT(DISTINCT NULLIF(BTRIM(o.category_norm), ''))
        AS nonblank_distinct_categories,
    CASE
        WHEN m.is_closed IS FALSE
            THEN 'NOT_FINAL'
        WHEN COUNT(o.event_id) <> m.expected_rows
            THEN 'ROW_COUNT_MISMATCH'
        WHEN COUNT(o.event_id) = 0
            THEN 'EMPTY_SNAPSHOT'
        ELSE 'CANDIDATE_READY'
    END AS snapshot_readiness
FROM dq_category_snapshot_manifest AS m
LEFT JOIN dq_category_observation AS o
  ON o.snapshot_id = m.snapshot_id
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
WHERE m.snapshot_id IN ($1, $2)
  AND m.tenant_id = $3
  AND m.source_system = $4
GROUP BY
    m.snapshot_id, m.tenant_id, m.source_system,
    m.window_start, m.window_end,
    m.category_mapping_version,
    m.source_contract_version,
    m.is_closed, m.expected_rows
ORDER BY m.snapshot_id;
```

**Do not skip these steps outside this SQL:**

1. There must be **exactly two manifests** for baseline/current (with distinct IDs); if only one row returns, comparison is not permitted.
2. Both `category_mapping_version` values and population definitions must be compatible; if different, re-normalize to **one approved mapping version** or return `MAPPING_MISMATCH`.
3. Event sets must be closed with **source evidence**, not merely `observed_rows = expected_rows` against a flawed manifest.
4. `null_or_blank_category_rows` must be monitored; snapshots with differing NULL rates can create false drift in the non-null slice.
5. Because the table enforces a unique key, `COUNT(o.event_id)` prevents double-counting identical keys; however, it **does not prove** source events were not lost prior to ingestion.
6. `CANDIDATE_READY` is only a **partial check**, not a full data quality gate `PASS`.

A snapshot with 100 events where 80 lack a category still passes row count checks; the distribution over the remaining 20 values **does not represent** the full source. Explicitly report `valid_category_rows` and `null_rate`.

## 11. SQL: detecting new and disappeared values

Run this query once **preflight PASSes** and both snapshots share mapping/scope. The query compares populated `category_norm` values without automatically treating `NULL` as a category.

```sql
-- $1 = baseline snapshot; $2 = current snapshot
-- $3 = tenant_id;        $4 = source_system
WITH baseline_counts AS (
    SELECT
        category_norm AS category,
        COUNT(*)::BIGINT AS n
    FROM dq_category_observation
    WHERE snapshot_id = $1
      AND tenant_id = $3
      AND source_system = $4
      AND category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY category_norm
),
current_counts AS (
    SELECT
        category_norm AS category,
        COUNT(*)::BIGINT AS n
    FROM dq_category_observation
    WHERE snapshot_id = $2
      AND tenant_id = $3
      AND source_system = $4
      AND category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY category_norm
),
totals AS (
    SELECT
        COALESCE(
            (SELECT SUM(n) FROM baseline_counts), 0
        ) AS baseline_nonnull_rows,
        COALESCE(
            (SELECT SUM(n) FROM current_counts), 0
        ) AS current_nonnull_rows
),
compared AS (
    SELECT
        COALESCE(b.category, c.category) AS category,
        COALESCE(b.n, 0) AS baseline_rows,
        COALESCE(c.n, 0) AS current_rows,
        CASE
            WHEN b.category IS NULL THEN 'NEW'
            WHEN c.category IS NULL THEN 'DISAPPEARED'
            ELSE 'PERSISTING'
        END AS category_state
    FROM baseline_counts AS b
    FULL OUTER JOIN current_counts AS c
      ON c.category = b.category
)
SELECT
    x.category,
    x.category_state,
    x.baseline_rows,
    x.current_rows,
    ROUND(
        100.0 * x.baseline_rows
        / NULLIF(t.baseline_nonnull_rows, 0), 4
    ) AS baseline_share_pct,
    ROUND(
        100.0 * x.current_rows
        / NULLIF(t.current_nonnull_rows, 0), 4
    ) AS current_share_pct,
    ROUND(
        100.0 * x.current_rows
        / NULLIF(t.current_nonnull_rows, 0)
        - 100.0 * x.baseline_rows
        / NULLIF(t.baseline_nonnull_rows, 0),
        4
    ) AS share_change_percentage_points
FROM compared AS x
CROSS JOIN totals AS t
ORDER BY
    CASE x.category_state
        WHEN 'NEW' THEN 1
        WHEN 'DISAPPEARED' THEN 2
        ELSE 3
    END,
    x.category;
```

The query returns **one row per category in the union of both sets**, with frequencies, shares, and states.

- `NEW`: category has at least one row in current and zero in baseline.
- `DISAPPEARED`: present in baseline, zero rows in current.
- `PERSISTING`: present in both, though shares can still shift substantially.
- `share_change_percentage_points` is **percentage points**, not relative percentage change. For example, 60% → 40% is **−20 pp**, corresponding to **−33.33% relative**.

If either snapshot has zero non-null values, its denominator is 0 and shares become `NULL`: **block the comparison in preflight**, rather than interpreting every value in the non-empty period as "new" or "disappeared".

### 11.1. Computing new and disappeared shares from stored comparison results

Suppose the query above is materialized into `dq_category_change_result` with `run_id`, `category_state`, `baseline_rows`, `current_rows`, unique by `(run_id,category)`:

```sql
SELECT
    run_id,
    SUM(current_rows) FILTER (
        WHERE category_state = 'NEW'
    ) AS new_value_rows,
    SUM(baseline_rows) FILTER (
        WHERE category_state = 'DISAPPEARED'
    ) AS disappeared_prior_rows,
    COUNT(*) FILTER (
        WHERE category_state = 'NEW'
    ) AS new_distinct_values,
    COUNT(*) FILTER (
        WHERE category_state = 'DISAPPEARED'
    ) AS disappeared_distinct_values,
    COUNT(*) FILTER (
        WHERE category_state = 'PERSISTING'
    ) AS retained_distinct_values,
    ROUND(
        100.0 * COALESCE(SUM(current_rows) FILTER (
            WHERE category_state = 'NEW'
        ),0) / NULLIF(SUM(current_rows),0), 2
    ) AS new_row_share_pct,
    ROUND(
        100.0 * COALESCE(SUM(baseline_rows) FILTER (
            WHERE category_state = 'DISAPPEARED'
        ),0) / NULLIF(SUM(baseline_rows),0), 2
    ) AS disappeared_prior_share_pct
FROM dq_category_change_result
WHERE run_id = $1
GROUP BY run_id;
```

`dq_category_change_result` here refers to the **stored result table from Section 11**, not a table created by the DDL in Section 9. To run this aggregation, the ETL must create the result table/schema and insert one row per category per `run_id`; do not assume the table exists automatically.

Both **new value count** and **new row share** must be reported: a new category covering 0.01% of rows and one covering 40% of rows do not have the same impact.

## 12. SQL: measuring entropy, effective diversity, and HHI

The standalone query below computes these metrics per snapshot using PostgreSQL `NUMERIC`/`LN`. `NULL` or blank categories are excluded per contract, and missing rates must be reported alongside.

```sql
WITH periods AS (
    SELECT
        'baseline'::TEXT AS period,
        category_norm
    FROM dq_category_observation
    WHERE snapshot_id = $1
      AND tenant_id = $3
      AND source_system = $4

    UNION ALL

    SELECT
        'current'::TEXT AS period,
        category_norm
    FROM dq_category_observation
    WHERE snapshot_id = $2
      AND tenant_id = $3
      AND source_system = $4
),
counts AS (
    SELECT
        period,
        category_norm,
        COUNT(*)::NUMERIC AS n
    FROM periods
    WHERE category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY period, category_norm
),
shares AS (
    SELECT
        period,
        category_norm,
        n,
        n / NULLIF(
            SUM(n) OVER (PARTITION BY period), 0
        ) AS p
    FROM counts
)
SELECT
    period,
    SUM(n) AS nonnull_rows,
    COUNT(*) AS distinct_categories,
    ROUND(-SUM(p * LN(p)), 6) AS shannon_entropy_nats,
    ROUND(EXP(-SUM(p * LN(p))), 4)
        AS effective_categories,
    ROUND(SUM(p * p), 6) AS hhi,
    ROUND(1 - SUM(p * p), 6) AS simpson_diversity
FROM shares
GROUP BY period
ORDER BY period;
```

Only `n>0` enters `shares`, so `LN(0)` is never evaluated. If a snapshot has zero valid rows, the query **produces no row** for that period; preflight must flag `NOT_MEASURED` rather than misreading a missing row as entropy = 0.

**Statistical note:** `PERCENTILE_CONT` does not appear here because we are measuring category frequencies, not the median of a continuous numeric variable. These metrics are **descriptive statistics over observed data**, without hypothesis tests or confidence intervals. If sample sizes or source mix shift, explain that before applying thresholds.

### 12.1. Total variation distance in SQL

Once you have the **category-level result table** from Section 11 with counts over the same value set, you can compute TVD. Assume `dq_category_change_result(run_id, baseline_rows, current_rows)`:

```sql
WITH totals AS (
    SELECT
        run_id,
        SUM(baseline_rows)::NUMERIC AS b_total,
        SUM(current_rows)::NUMERIC AS c_total
    FROM dq_category_change_result
    WHERE run_id = $1
    GROUP BY run_id
)
SELECT
    t.run_id,
    CASE
        WHEN t.b_total > 0 AND t.c_total > 0
        THEN
            SUM(ABS(
                r.baseline_rows::NUMERIC / t.b_total
                - r.current_rows::NUMERIC / t.c_total
            )) / 2
        ELSE NULL
    END AS total_variation_distance
FROM totals AS t
JOIN dq_category_change_result AS r
  ON r.run_id = t.run_id
GROUP BY t.run_id, t.b_total, t.c_total;
```

TVD measures distance over the **union of value sets**. For the Section 3 example, TVD = **0.30**. It equals 0 whenever two normalized distributions have identical shares, whether total rows are 100 or 10,000; therefore, track **volume drift** separately.

### 12.2. Jaccard from the category change table

```sql
SELECT
    run_id,
    COUNT(*) FILTER (
        WHERE category_state = 'PERSISTING'
    )::NUMERIC
    / NULLIF(COUNT(*),0) AS category_jaccard
FROM dq_category_change_result
WHERE run_id = $1
GROUP BY run_id;
```

The comparison table has **one row per category in the union**, so `COUNT(*)` is `|V_B ∪ V_C|`. If both sets are empty, the metric is undefined under this contract; **do not assign Jaccard=1** and declare both periods healthy.

## 13. Java 17+: computing metrics from frequency tables

This example takes **`Map<category,count>` already normalized, scope-matched, mapping-version-aligned, and closed**. It uses only valid categories, excluding `NULL`. To avoid false conclusions on unfinalized data, the function requires `baselineClosed` and `currentClosed` flags and rejects empty distributions or invalid counts.

```java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public final class CategoryDriftMetrics {
    public enum State { READY, NOT_FINAL, NO_CATEGORIZED_DATA }

    public record Diversity(
        long rows,
        int distinctCategories,
        double entropyNats,
        double effectiveCategories,
        double hhi
    ) {}

    public record Comparison(
        Set<String> newValues,
        Set<String> disappearedValues,
        Set<String> retainedValues,
        long newValueRows,
        long disappearedPriorRows,
        double newRowShare,
        double disappearedPriorShare,
        double jaccard,
        double totalVariation,
        Diversity baseline,
        Diversity current
    ) {}

    public record Result(State state, Comparison comparison) {}

    private static long checkedTotal(Map<String, Long> counts) {
        if (counts == null)
            throw new IllegalArgumentException("Missing counts");

        long total = 0;
        for (Map.Entry<String, Long> entry : counts.entrySet()) {
            String category = entry.getKey();
            Long n = entry.getValue();
            if (category == null || category.isBlank()
                    || n == null || n <= 0) {
                throw new IllegalArgumentException(
                    "Invalid category/count"
                );
            }
            total = Math.addExact(total, n);
        }
        return total;
    }

    private static Diversity diversity(
            Map<String, Long> counts, long total) {
        double entropy = 0;
        double hhi = 0;
        for (long n : counts.values()) {
            double p = n / (double) total;
            entropy -= p * Math.log(p);
            hhi += p * p;
        }
        return new Diversity(
            total, counts.size(), entropy, Math.exp(entropy), hhi
        );
    }

    public static Result compare(
            Map<String, Long> baseline,
            Map<String, Long> current,
            boolean baselineClosed,
            boolean currentClosed) {

        // Unfinalized snapshot: drift evaluation not permitted.
        if (!baselineClosed || !currentClosed)
            return new Result(State.NOT_FINAL, null);

        long bTotal = checkedTotal(baseline);
        long cTotal = checkedTotal(current);
        if (bTotal == 0 || cTotal == 0)
            return new Result(State.NO_CATEGORIZED_DATA, null);

        Set<String> union = new TreeSet<>(baseline.keySet());
        union.addAll(current.keySet());

        Set<String> retained = new TreeSet<>(baseline.keySet());
        retained.retainAll(current.keySet());

        Set<String> appeared = new TreeSet<>(current.keySet());
        appeared.removeAll(baseline.keySet());

        Set<String> disappeared =
            new TreeSet<>(baseline.keySet());
        disappeared.removeAll(current.keySet());

        long newRows = 0;
        for (String category : appeared) {
            newRows = Math.addExact(
                newRows, current.get(category)
            );
        }

        long vanishedPriorRows = 0;
        for (String category : disappeared) {
            vanishedPriorRows = Math.addExact(
                vanishedPriorRows, baseline.get(category)
            );
        }

        double distance = 0;
        for (String category : union) {
            double pB = baseline.getOrDefault(category, 0L)
                / (double) bTotal;
            double pC = current.getOrDefault(category, 0L)
                / (double) cTotal;
            distance += Math.abs(pB - pC);
        }

        Comparison metrics = new Comparison(
            Set.copyOf(appeared),
            Set.copyOf(disappeared),
            Set.copyOf(retained),
            newRows,
            vanishedPriorRows,
            newRows / (double) cTotal,
            vanishedPriorRows / (double) bTotal,
            retained.size() / (double) union.size(),
            distance / 2,
            diversity(baseline, bTotal),
            diversity(current, cTotal)
        );
        return new Result(State.READY, metrics);
    }

    public static void main(String[] args) {
        Map<String, Long> baseline = Map.of(
            "A", 60L, "B", 30L, "C", 10L
        );
        Map<String, Long> current = Map.of(
            "A", 40L, "B", 40L, "D", 20L
        );

        Result result = compare(
            baseline, current, true, true
        );
        Comparison x = result.comparison();
        System.out.println(result.state());              // READY
        System.out.println(x.newValues());               // [D]
        System.out.println(x.disappearedValues());       // [C]
        System.out.println(x.newRowShare());             // 0.2
        System.out.println(x.disappearedPriorShare());   // 0.1
        System.out.println(x.jaccard());                 // 0.5
        System.out.println(x.totalVariation());          // ~0.3
        System.out.printf("%.6f%n",
            x.baseline().entropyNats());                 // ~0.897946
        System.out.printf("%.6f%n",
            x.current().entropyNats());                  // ~1.054920
    }
}
```

**What this code does not do automatically:**

- Does not load/generate manifests or prove snapshot completeness; the two `...Closed` flags are input preconditions, not replacements for **reconciliation**.
- Does not convert `category_raw` to canonical. The normalizer must run beforehand using the same version for both periods.
- Does not verify whether a new code belongs to the **effective-date allowlist**.
- Does not verify that both windows share population, duration, and cutoffs.
- Does not handle missing/null categories because the `Map` intentionally contains categorized values only; monitor missing rates separately.
- Does not apply anomaly thresholds to auto-delete or alter data.
- Does not estimate statistical uncertainty; descriptive statistics from two samples vary due to finite sampling.

Java uses `double` for shares, logarithms, and entropy because these are **analytical indices**; for money or values requiring exact decimal arithmetic, use `BigDecimal`. For huge datasets, guard against overflow when summing counts; `Math.addExact` fails explicitly instead of silently overflowing `long`.

## 14. Separating signals from conclusions: multi-layer quality gates

A clean design uses **at least three check groups**.

### 14.1. Hard rules on validity and conservation

| Rule | On violation | Rationale |
|---|---|---|
| Category outside **active closed catalog** | `BLOCK/INVALID_CATEGORY` per policy | Disallowed value, regardless of frequency |
| Missing source events vs. manifest | `BLOCK/UNKNOWN` | Distribution is untrustworthy |
| Duplicate event keys inflating row counts | `BLOCK or quarantine` | Distribution may be skewed by retries |
| `NULL` in mandatory category | `INVALID/MISSING` | Must not be hidden inside entropy |
| Two periods use incompatible mapping versions | `NOT_COMPARABLE` | NEW/DISAPPEARED may be spurious |
| Unfinalized snapshot or inside allowed lateness | `NOT_FINAL` | Do not conclude absence of late-arriving types |

### 14.2. Soft statistical signals

- `new-row-share` exceeds per-source threshold.
- A previously well-supported category vanishes for **multiple periods**.
- Unusually large `|Δentropy|` or `|Δeffective_categories|` relative to history.
- High `TVD`, low `Jaccard`.
- Sharp HHI increase, showing concentration in a few groups.
- Rising NULL rate, `OTHER` share, or singleton label count.
- Shifts within **top categories** even when no value appears or disappears.

Thresholds should be **calibrated on baselines and validation sets**, split by tenant/source/seasonality. For closed-catalog codes, do not wait for TVD to breach before blocking. For open product tags, rising new values can be normal.

### 14.3. Suggested statuses

| Status | Meaning |
|---|---|
| `PASS` | Sufficient evidence, soft thresholds unmet, hard rules satisfied |
| `WARN_DISTRIBUTION_SHIFT` | Shift large enough to investigate, error not yet confirmed |
| `REVIEW_NEW_VALUES` | New types require meaning/catalog verification |
| `REVIEW_DISAPPEARANCE` | Meaningful/well-supported type no longer appears |
| `NOT_FINAL` | One period unfinalized; formal comparison blocked |
| `NOT_COMPARABLE` | Scope or mapping differs |
| `NO_CATEGORIZED_DATA` | A period has zero valid categories to compute a distribution |
| `BLOCK_INVALID_VALUE` | Hard catalog/validity breach |
| `BLOCK_RECONCILIATION` | Missing, excess, or duplicated events; cannot gate on distribution |

**Do not force every new value to be an error.** Data can introduce a valid, approved new type; the right status is `EXPECTED_CHANGE` or `REVIEW_COMPLETED_BUSINESS_CHANGE`, alongside evidence and effective date.

## 15. Tracking over time and managing change

### 15.1. Baseline drift vs. transient fluctuation

A new value appearing for one week and vanishing the next may be a **temporary ingestion bug**, test code, or normal rare-sample behavior. A value growing steadily over eight weeks may reflect a **real trend**.

A time-series dashboard should store:

- `baseline_version`, `current_snapshot_id`, `as_of`.
- `new_distinct_values`, `new_row_share_pct`, `disappeared_distinct_values`, `disappeared_prior_share_pct`.
- `distinct_count`, `entropy`, `effective_categories`, `HHI`, `TVD`, `Jaccard`.
- `null_rate`, `OTHER_share`, `top_k_share`, `singleton_category_count`.
- `raw_rows`, `nonnull_rows`, `manifest_coverage`, `late_event_rows`.
- `source_contract_version`, `normalizer_version`, `mapping_version`.
- `alert_count`, `confirmed_dq_error_count`, `confirmed_business_change_count`, `false_alert_count`.
- `review_age_p95`, owner, approval docs, backfill/replay history.

When reporting to business users, display **the specific new/disappeared values** and their contributions rather than just one aggregate drift score.

### 15.2. Why not refresh baselines arbitrarily?

If a pipeline changes a mapping and immediately updates the baseline with the new data, the shift from `PICKUP` to `LOCKER` vanishes from alerts. Instead:

1. Freeze the baseline before deploying.
2. Run a **shadow comparison** between old and new mappings/rules on the same data.
3. Record relabeled row counts and values appearing/disappearing due to **mapping**.
4. Have the data owner approve the new taxonomy version.
5. Create a new versioned baseline, tracking the cutover period.
6. Retain metrics/alerts under the old baseline for historical investigation.

Never retroactively rename old codes without preserving evidence, especially when consumers must reproduce previously published reports.

### 15.3. Cohort drift and sensitive data

If source mix changes (e.g., 80% web → 80% app), overall category distributions can shift even when **within-channel** distributions stay unchanged. That is a **mix shift**, distinct from true behavior shifts inside each channel.

When needed, compute metrics by **source/channel/region/product type**, then explain the contribution of changing group weights. Never segment by sensitive attributes without justification, authorization, and privacy controls. Dashboards should use sufficiently large groups and safe aggregates.

## 16. Runbook for investigating new or disappeared values

1. **Confirm the comparison:** which two periods, `as_of`, source/tenant, grain, and mapping version?
2. **Check readiness:** manifest, watermark, expected event count, completeness, duplicate keys, and unfinalized partitions.
3. **Compare raw vs. canonical:** did source codes actually change, or did mapping/version change?
4. **Classify new values:** open vs. closed catalog? Permitted as of what effective date? Valid replacement/alias?
5. **Investigate disappeared values:** retired by business, randomly rare, missing source, bad filter, or remapped? How many rows previously?
6. **Measure impact:** new share, vanished prior share, top-k shift, TVD, entropy, NULL rate, affected consumers.
7. **Check timing/seasonality:** do windows match in weekday/campaign/season, or did `BACKFILL`/`REPLAY` run mode skew counts?
8. **Cross-check source evidence:** upstream event-producer reports, release notes, active catalogs, verified ledgers.
9. **Decide:** `CONFIRMED_DATA_ISSUE`, `EXPECTED_BUSINESS_CHANGE`, `SAMPLING_VARIATION`, or `UNRESOLVED`.
10. **Remediate and audit:** fix mapping/source, replay idempotently, reconcile key sets, and update reports with versions; never delete old audit trails.

**Never replace new labels with the most common label or delete rows with rare codes** just to bring entropy back to normal. If a new value is valid, update the catalog with data-owner approval; if it is a bug, fix it using source evidence and proper mapping rules.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Tracking only distinct count | Misses A/B/C → A/B/D, or share shifts | Track support sets, shares, and TVD/entropy |
| Equating NEW with INVALID | Falsely blocks valid new code launches | Use effective-dated allowlists and approval workflows |
| Equating DISAPPEARED with DELETE | False alarms when rare codes do not appear | Consider support, sample size, and consecutive periods |
| Comparing periods with different scope/industry/tenant | Drift caused by population mismatch | Lock cohorts and source contracts |
| Baseline mapping differs from current | False new/missing due to renamed codes | Apply identical canonical mapping version; audit migrations |
| Turning NULL into `UNKNOWN` arbitrarily | Hides completeness, distorts entropy | Separate NULL metrics; use UNKNOWN only if business-meaningful |
| Comparing distinct counts on n=100 vs. n=1M | Distinct count rises purely from larger sample | Report sample size, share metrics, and policy-backed estimators |
| Computing entropy before verifying completeness | Distribution looks normal despite missing partitions | Manifest + key reconciliation + finalization gate |
| Including current data in baseline | Leakage; drift absorbs itself | Immutable historical baseline snapshots |
| Computing `LN(0)`/PSI without smoothing | Infinities or arithmetic errors | Evaluate on p>0 only, or use versioned smoothing |
| One drift threshold for every dataset | Alert storms or missed risks | Tune thresholds by source/type/cadence and validation |
| Looking only at per-category drift | Misses correlated outages or volume drops | Track group totals, null rate, coverage, source-to-target |

## 18. Practice exercises with answers

### 18.1. Exercise A — New values, disappeared values, and diversity

A `delivery_method` field has two finalized periods:

| Code | Baseline | Current |
|---|---:|---:|
| A | 60 | 40 |
| B | 30 | 40 |
| C | 10 | 0 |
| D | 0 | 20 |
| **Total** | **100** | **100** |

**Tasks:**

1. Find the sets of newly appeared, disappeared, and persisting codes.
2. Compute distinct count for each period; can distinct count alone detect the change?
3. Compute new-row-share, disappeared-prior-share, and Jaccard.
4. Compute TVD.
5. Compute Shannon entropy, effective categories, HHI, and Simpson diversity for each period.
6. Can you conclude C was deleted by the source and D is an invalid value?

**Answers A:**

1. `NEW={D}`, `DISAPPEARED={C}`, `PERSISTING={A,B}`.
2. Distinct count **3 → 3**; this metric **does not** detect the code swap.
3. New share `20/100=20%`, disappeared prior share `10/100=10%`, Jaccard `2/4=0.5`.
4. TVD `=1/2×(0.2+0.1+0.1+0.2)=0.30`.
5. `H_B≈0.897946`, `H_C≈1.054920`; `exp(H_B)≈2.455`, `exp(H_C)≈2.872`; HHI **0.46 → 0.36**, Simpson **0.54 → 0.64**.
6. **No.** C may simply not have occurred or been legitimately retired; D may be a valid new code or a mapping error. Check source catalogs, release notes, manifests, and normalization versions.

### 18.2. Exercise B — A rare category does not appear

Category `RARE` has an assumed baseline rate of **1%**, with the source generating independent records under constant conditions. This period has only **50** records, and `RARE` is absent.

**Questions:**

1. What is the probability of missing this category if the true distribution is unchanged?
2. Should `RARE` be immediately deleted from the catalog?
3. If record count rises to **500** and it is still absent, how does the assessment change?
4. What prevents this probability calculation from applying directly in practice?

**Answers B:**

1. `(1−0.01)^50≈0.605`, or about **60.5%**.
2. **No.** Absence in one small-sample period is plausible by chance.
3. `(0.99)^500≈0.00657`, about **0.66%** under the assumptions; a much stronger signal worth investigating, though still not proof the code was deleted.
4. Non-independent data, seasonality, population shifts, `p` being only a baseline estimate, ingestion bugs, and lateness all affect real inference.

### 18.3. Exercise C — NULL rises while non-null shares look stable

Baseline has **1,000 rows**, with **10 NULLs** in category. Current has **1,000 rows**, with **200 NULLs**. Among non-nulls, A/B/C shares remain nearly constant.

**Tasks:**

1. Compute the null rate for both periods.
2. What issue can looking solely at Jaccard or TVD on non-null rows miss?
3. Propose gate checks before publishing the current distribution.
4. Should the 200 NULLs be converted to `OTHER` so charts add up to 100%?

**Answers C:**

1. Baseline `10/1000=1%`, current `200/1000=20%`: up **19 percentage points**.
2. Misses the **sharp drop in completeness**; the 800 categorized records may not represent the full source.
3. Reconcile schema, mapping version, manifest, source events, raw quality, and parser errors; alert/block per approved completeness thresholds before relying on distribution scores.
4. **No.** Use `OTHER` only when defined with clear business meaning in the contract and preserve evidence. Arbitrarily replacing NULLs masks source defects.

### 18.4. Exercise D — Mapping renames a code

A source has three codes `STANDARD, EXPRESS, PICK_UP`. After a deployment, raw values change from `PICK_UP` to `PICKUP` while the business meaning is unchanged.

**Questions:**

1. If raw strings are compared directly, what does the algorithm report?
2. What must be done to prevent false novelty?
3. Why not simply update all historical records to `PICKUP` and discard raw?
4. If `PICKUP` is actually a new delivery type rather than an alias, how must handling differ?

**Answers D:**

1. Reports `NEW={PICKUP}`, `DISAPPEARED={PICK_UP}`.
2. Confirm definitions with the source owner and normalize both periods to the **same mapping version**; preserve mapping lineage, effective dates, and versions.
3. Overwriting destroys reproducibility and historical source-change auditability, and risks corrupting records with different past meanings.
4. Keep both categories distinct and annotate the new value with **launch/allowlist evidence**. Drift can be a valid business change rather than a data error.

### 18.5. Exercise E — Choosing a gate for incomplete data

Source `WEB` has 10,000 events per its manifest. The accepted table holds 9,700 events, of which 700 lack a category. A dashboard computes `distinct_count=15` and `entropy=2.1` on the 9,000 non-null rows.

**Tasks:**

1. Compute source event coverage and accepted null rate.
2. Can `entropy=2.1` be used to conclude the dataset meets quality requirements?
3. Which statuses should be reported?
4. If the missing 300 events arrive and the 700 NULL categories are fixed the next day, how should the old report be handled?

**Answers E:**

1. Coverage `9700/10000=97%`; null rate within accepted `700/9700≈7.22%`. Categorized rows total 9,000, or **90%** of expected source events.
2. **No.** Entropy describes only the 9,000 categorized rows; it does not prove the 300 missing events and 700 NULL categories do not skew the distribution.
3. `ROW_COUNT_MISMATCH/BLOCK_RECONCILIATION` and `MISSING_CATEGORY` alert; entropy results should be tagged `NOT_COMPARABLE/PROVISIONAL` if policy disallows incomplete scoring.
4. Rerun on a new versioned snapshot/run, reconcile keys and mappings, recompute metrics, and preserve audit records for both the initial and recovered states. Never overwrite evidence showing the data was previously incomplete.

## 19. Key Takeaways

**Detecting new values, disappeared values, and diversity changes** requires at least three measurement layers: **the set of observed values**, **the frequency of each value**, and **distribution balance/concentration**. `COUNT(DISTINCT)` is insufficient; use **new/disappeared shares, Jaccard, TVD, Shannon entropy, effective categories, and HHI** with explicit denominators, windows, and normalization rules. Before firing alerts, check **finalized snapshots, source event completeness, null rates, period lengths, catalogs, and mapping versions**. A new value can be valid, a disappeared value can result from rare-sample randomness, and large drift can reflect real business change. Preserve **raw data, baselines, rules/versions, shares, and reconciliation evidence** to separate data errors from genuine changes and manage quality without silently altering or losing information.

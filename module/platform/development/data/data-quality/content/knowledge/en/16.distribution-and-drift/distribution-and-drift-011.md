# Avoiding Wrong Conclusions from Aggregate Metrics and Group Mix Shifts

## 1. When Every Group Improves Yet the Overall KPI Drops

A pipeline in the **DATA_QUALITY** module checks order data coming from two source systems: `DIRECT` (direct channel) and `LEGACY` (legacy system). Every record must have a valid `amount` per contract. Across the reference period and the current period, results are aggregated as follows:

| Period | Source | Orders to Check | Orders Passed | Pass Rate |
|---|---|---:|---:|---:|
| BASE | DIRECT | 900 | 810 | **90%** |
| BASE | LEGACY | 100 | 50 | **50%** |
| CURRENT | DIRECT | 100 | 95 | **95%** |
| CURRENT | LEGACY | 900 | 540 | **60%** |

Each source individually **improved**: DIRECT rose by **5 percentage points**, and LEGACY rose by **10 percentage points**. Yet the pass rate across all orders:

\[
\begin{aligned}
R_{\mathrm{BASE}}&=\frac{810+50}{900+100}=86\%,\\
R_{\mathrm{CURRENT}}&=\frac{95+540}{100+900}=63.5\%.
\end{aligned}
\]

The overall rate **dropped 22.5 percentage points**, even though both group-level rates increased. What is happening?

In BASE, DIRECT accounted for **90%** of orders; in CURRENT, DIRECT fell to only **10%**. Volume shifted sharply toward LEGACY—the source with a lower pass rate than DIRECT in both periods. This is an example of **Simpson’s paradox**: the trend of a metric within each subgroup can reverse direction when groups are pooled because **group weights/mix changed**.

**Neither calculation above is wrong.** They answer *two different questions*:

1. **How did the intrinsic quality of each source change?** Both DIRECT and LEGACY improved in this example.
2. **Across the entire current data mix, what share of records passed validation?** The overall rate fell because LEGACY now makes up a larger portion.

This is a classic scenario when assessing data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. A dashboard showing only `quality_pass_rate_total` can mislead operations into concluding: "every source degraded." Conversely, looking only at the two source-level rates might lead them to declare "quality got better" while ignoring the reality that most current data now sit in the high-risk source.

> **Key takeaway:** *The overall rate measures actual outcomes under the current mix; group-level rates measure outcomes within each group; a mix-standardized rate enables comparing two periods under the same set of weights.* These three quantities complement rather than replace one another.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **pooled rate from total numerator/denominator**, **unweighted average of group rates**, and **standardized rate under fixed weights**.
2. Recognize Simpson’s paradox, **composition/mix shift**, within-group change, and confounding risks.
3. Compute **change decomposition** into mix and within-group rate components, using both BASE weights and symmetric methods.
4. Design data slices by source, channel, tenant, product type, time, and grain without row multiplication.
5. Protect denominators against `INNER JOIN` bugs, `NULL` filtering, late-arriving data, duplicates, revisions, and taxonomy changes.
6. Practice with **PostgreSQL** and **Java 17**, producing explainable reports, monitoring distribution drift, and applying controlled quality gates.

## 2. Fixing Grain, Population, and Rate Definitions Before Grouping

There is no generic "quality rate." In this example, we measure the **proportion of records with valid amounts under a fixed rule**, at the **grain of one logical order** within a finalized snapshot.

| Component | Definition in Example |
|---|---|
| `rule_id` | `DQ-SALE-AMOUNT-VALIDITY`. |
| `rule_version` | `2026-12-v1` in both periods. |
| Grain | One `logical_order_id` after resolving retries/revisions. |
| Population | All logical orders in the two periods, confirmed complete per manifest and past SLA cutoff. |
| Segment | `source_system` within `DIRECT` / `LEGACY`. |
| Numerator | Count of orders with a final **`PASS`** rule verdict. |
| Denominator for observed pass rate | Count of in-scope orders with a final **`PASS/FAIL`** verdict. |
| Coverage denominator | Count of **expected** orders per manifest, including unarrived/unevaluated orders. |
| Time window | Two equivalent business-calendar periods, with fixed cutoffs and watermarks. |
| Normalization/taxonomy | Stable source codes; if renamed, mapped into a shared taxonomy. |

In the four rows of the example, **every expected order arrived and was evaluated as PASS/FAIL**: BASE has 1,000 orders and CURRENT has 1,000 orders. Thus `PASS/(PASS+FAIL)` equals `PASS/EXPECTED`. **Never automatically assume this holds in production.**

### 2.1. Distinguishing Expected, Observed, and Evaluated

- **Expected:** orders that the manifest/source ledger confirms must exist in the population.
- **Observed:** logical orders that arrived and were identified by `logical_order_id`.
- **Evaluated:** orders that already have a final `PASS` or `FAIL` verdict for the rule.
- **Not evaluated:** orders that have not arrived, cannot be parsed, lack evidence, or are under review.
- **Not applicable:** orders outside the rule's contractual scope (e.g., refunds governed by another rule), which must be excluded **before locking expected scope** or reported under a separate status.

**Do not treat unarrived data as an amount-validity `FAIL`**, because there is no amount yet to prove a violation. At the same time, **never count unarrived items as `PASS` or silently drop them from coverage**.

### 2.2. Conditions for Valid Grouping

To sum groups back into the full set, groups must form a **partition**:

1. **Mutually exclusive:** an order belongs to **one** source segment at a given finalized snapshot and grain.
2. **Collectively exhaustive:** every order in the evaluated set is assigned a segment or placed into a tracked missing/invalid bucket.
3. **Consistent rules:** both periods share the exact same source semantics, rule version, measurement unit, and cutoff.
4. **No silent guessing:** `source_system=NULL` must never be automatically inferred as DIRECT or LEGACY; metadata must be verified.
5. **No retry inflation:** an order with three receipts/raw rows remains one logical order if those are three deliveries of the same valid payload.

If groups are not mutually exclusive—for example, a transaction tagged with multiple product labels in a many-to-many join table—`SUM(group_count)` can exceed true total orders. You must pick one approved primary category or explicitly state that the metric sits at **order–category membership** grain rather than order grain.

### 2.3. Three Rates Answering Three Different Questions

Let `n_g` be the eligible record count in group `g`, `a_g` the PASS count, and `p_g=a_g/n_g`:

**Rate across all records (micro/pooled):**

\[
R_{\mathrm{pooled}}
=\frac{\sum_g a_g}{\sum_g n_g}
=\sum_g\underbrace{\frac{n_g}{\sum_h n_h}}_{w_g}p_g.
\]

**Unweighted average of group rates (macro):**

\[
R_{\mathrm{macro}}=\frac1G\sum_{g=1}^{G}p_g.
\]

**Rate standardized to a fixed mix `w_g^*`:**

\[
R_{\mathrm{standardized}}(t;w^*)
=\sum_g w_g^*p_{g,t},
\quad\sum_gw_g^*=1.
\]

All three formulas are valid for their **own questions and populations**. Never label `AVG(p_g)` as `overall_pass_rate` when readers expect a per-order rate.

## 3. Facing Simpson’s Paradox in the Numbers

### 3.1. Every Source Rate Goes Up

| Segment | BASE PASS/total | CURRENT PASS/total | Rate Change |
|---|---:|---:|---:|
| DIRECT | `810/900 = 90%` | `95/100 = 95%` | **+5.0 percentage pts** |
| LEGACY | `50/100 = 50%` | `540/900 = 60%` | **+10.0 percentage pts** |
| Overall | `860/1000 = 86%` | `635/1000 = 63.5%` | **−22.5 percentage pts** |

Do not write "DIRECT dropped from 810 to 95 PASS so DIRECT quality degraded": **the numerator shrank alongside group volume**, while `95/100 > 810/900`. Conversely, do not write "LEGACY went from 50 to 540 PASS, so LEGACY quality jumped 10.8×": recorded volume grew 9×, whereas the rate rose from 50% to 60%.

### 3.2. Mix Weights Flip Direction

| Segment | BASE Count | BASE Weight | CURRENT Count | CURRENT Weight |
|---|---:|---:|---:|---:|
| DIRECT | 900 | `0.90` | 100 | `0.10` |
| LEGACY | 100 | `0.10` | 900 | `0.90` |
| Total | 1,000 | 1.00 | 1,000 | 1.00 |

```mermaid
flowchart TD
    A["BASE: 90% DIRECT + 10% LEGACY"] --> B["Pooled PASS = 86%"]
    C["CURRENT: 10% DIRECT + 90% LEGACY"] --> D["Pooled PASS = 63.5%"]
    E["DIRECT 90% -> 95% (improved)"] --> F["Within-group trend: UP"]
    G["LEGACY 50% -> 60% (improved)"] --> F
    B --> H["Overall KPI: DOWN 22.5 percentage pts"]
    D --> H
    F --> I["Separate quality effect from mix effect"]
    H --> I
```

### 3.3. Computing the Exact Pooled Rate

In BASE:

\[
R_B=0.90(0.90)+0.10(0.50)
=0.81+0.05=0.86.
\]

In CURRENT:

\[
R_C=0.10(0.95)+0.90(0.60)
=0.095+0.54=0.635.
\]

This is not a division error, nor does it **mean CURRENT is "worse across every source"**. It means **under the current mix**, more orders belong to the source with a relatively lower pass rate.

### 3.4. An Unweighted Mean of Source Rates Tells a "Different Story"

Taking the unweighted mean:

\[
R_{\mathrm{macro},B}
=\frac{90\%+50\%}{2}=70\%.
\]

\[
R_{\mathrm{macro},C}
=\frac{95\%+60\%}{2}=77.5\%.
\]

The macro average increases by **7.5 percentage points** while the pooled rate drops by **22.5 percentage points**. Both results can be true simultaneously:

- `macro` answers "on average, what is the pass rate of a **source**?", treating DIRECT and LEGACY as equally important.
- `pooled` answers "if you pick a random **order in the current population**, what is the probability it is PASS?", where every order contributes equally.

**The mistake** is slapping the label `quality_pass_rate_total` onto macro and interpreting it as pooled, or using pooled to judge a single source's intrinsic quality without mentioning mix.

## 4. Holding Group Mix Fixed for Fair Cross-Period Comparison

Another lens asks: "If the **DIRECT/LEGACY mix had stayed as in BASE**, what KPI would current group rates produce?"

Fix `w^*=(0.90,\,0.10)` (BASE source weights) and apply them to CURRENT rates:

\[
R_{C\mid w_B}
=0.90(0.95)+0.10(0.60)
=0.915=91.5\%.
\]

The standardized current rate of **91.5%** exceeds the actual BASE rate of **86%** by **5.5 percentage points**. You can state: *holding BASE mix constant, within-group rate improvements yield a 5.5 percentage-point standardized gain*.

**Never claim CURRENT actually achieved 91.5% in reality.** This is a **standardized counterfactual**. CURRENT's observed rate remains **63.5%** and must be reported when describing the actual condition of real orders.

### 4.1. Sequential Decomposition: Change Rates, Then Change Mix

Write `w_{g,B}, w_{g,C}` for group weights across the two periods; `p_{g,B}, p_{g,C}` for PASS rates:

\[
R_C-R_B=
\underbrace{\sum_g w_{g,B}(p_{g,C}-p_{g,B})}
_{\text{rate change, holding BASE mix}}
+
\underbrace{\sum_g (w_{g,C}-w_{g,B})p_{g,C}}
_{\text{mix change, holding CURRENT rates}}.
\]

Plugging in the example:

**Within-group effect under BASE mix:**

\[
0.90(0.95-0.90)+0.10(0.60-0.50)
=0.045+0.010
=\boxed{+5.5\text{ percentage points}}.
\]

**Mix-shift effect under CURRENT rates:**

\[
(0.10-0.90)(0.95)
+(0.90-0.10)(0.60)
=-0.76+0.48
=\boxed{-28.0\text{ percentage points}}.
\]

Summing both effects:

\[
+5.5-28.0
=-22.5\text{ percentage points}.
\]

This is an **exact algebraic decomposition**. It attributes contributions according to **an assumed ordering**: first changing group rates under BASE weights, then changing weights to CURRENT. It **does not by itself prove causality**—for instance, shifting from DIRECT to LEGACY may simultaneously stem from seasonality or product policy.

### 4.2. Decomposition Order Affects What You Call "Contribution"

If you change **weights first**, then group rates, the components differ while the sum remains −22.5 percentage points. To avoid ordering dependence, you can use a symmetric decomposition (*midpoint/Shapley-style two-factor decomposition*):

\[
\Delta_{\mathrm{within}}^{sym}
=\sum_g\frac{w_{g,B}+w_{g,C}}{2}
(p_{g,C}-p_{g,B});
\]

\[
\Delta_{\mathrm{mix}}^{sym}
=\sum_g(w_{g,C}-w_{g,B})
\frac{p_{g,B}+p_{g,C}}{2}.
\]

From the example:

\[
\Delta_{\mathrm{within}}^{sym}
=0.50(0.05)+0.50(0.10)
=\boxed{+7.5\text{ percentage points}};
\]

\[
\Delta_{\mathrm{mix}}^{sym}
=(-0.80)(0.925)+(0.80)(0.55)
=\boxed{-30.0\text{ percentage points}}.
\]

\[
+7.5-30.0=-22.5\text{ percentage points}.
\]

The two methods do not contradict each other: they simply allocate the **interaction term between weights and rates** differently. When reporting, state `decomposition_method`, reference weights, and version; never quote `−28` in one report and `−30` in another as if real performance changed.

### 4.3. How to Choose Reference Weights

| Reference Weight `w^*` | Question Supported | Warning |
|---|---|---|
| BASE mix | Holding the old mix constant, how did source quality change? | Can grow stale if BASE no longer represents the business. |
| CURRENT mix | Applying the new mix to both periods, how do they compare? | Current may be distorted by missing or late-arriving data. |
| Business-approved target mix | KPI standardized to the target customer/source mix. | Weights must have an owner, effective date, and sum = 1. |
| External reference mix | Compare multiple units on a single reference population. | Reference must be compatible and cover all segments. |

A standardized rate is meaningful only when **each group has an evaluable rate** across periods, groups share definitions, and sample sizes are sufficient. If a new group appears with **no baseline numbers**, you cannot assign rate 0 and standardize as if nothing happened. Emit `NEW_SEGMENT_NO_REFERENCE`, compare over common segments with a scoped label, or apply an approved model/mapping.

## 5. Failure Modes Beyond Simpson’s Paradox

### 5.1. An Average of Rates Is Not the Rate of Totals

A campaign has two sources:

| Source | Passed | Evaluated | Rate |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 100 | 200 | 50% |

`AVG(90%, 50%) = 70%` is the **macro source rate**, whereas the rate across all records is `109/210 ≈ 51.90%`. Neither is mathematically "more correct"; the label and analytical question determine which to use.

### 5.2. Numerator Grows While Rate Drops—or Vice Versa

In the main dataset, LEGACY went `50→540` PASS yet its rate only went `50%→60%` because total orders grew `100→900`. Looking only at raw counts can trick readers into thinking quality multiplied proportionally, overlooking the `360` FAIL orders in CURRENT.

### 5.3. Filtering on Passed Records Makes the Denominator Disappear

```sql
-- WRONG if the goal is pass rate across all expected events:
SELECT COUNT(*) AS passed_orders
FROM dq_validation_results
WHERE run_id = :run_id
  AND outcome = 'PASS';
-- COUNT(PASS) cannot yield a pass rate without expected/evaluated counts.
```

Similarly, taking `AVG(amount)` after filtering out `amount IS NULL` averages only **present values**, without confirming data completeness. If NULLs concentrate in LEGACY, `AVG` or the current distribution reflects only observed values and suffers from **selection bias**.

### 5.4. Looking Only at Total `COUNT(*)` Hides Selective Missingness

Two days both have 1,000 orders, yet:

- Day A: 900 DIRECT + 100 LEGACY.
- Day B: 100 DIRECT + 900 LEGACY.

Identical total counts **do not rule out** a missing DIRECT partition or accidentally duplicated LEGACY partitions. You must reconcile manifests, source watermarks, and expected IDs **by group**, not solely by daily total.

### 5.5. Double-Counting the Same Entity

Joining `orders` with `order_items` and running `COUNT(*)` counts a three-item order three times. If 5-item orders belong mostly to LEGACY, source share gets inflated and the pooled quality rate shifts. Never toss in `DISTINCT` casually to "fix" it: fix the grain and pre-aggregate/deduplicate on authoritative keys.

### 5.6. Taxonomy Changes Between Periods

If current renames `LEGACY` to `PARTNER_OLD` without mapping, the system may report "LEGACY vanished, PARTNER_OLD appeared", even though it is the exact same source. You need `taxonomy_version`, an effective-dated mapping table, and owner-approved merge/split rules.

### 5.7. Slicing Data After Seeing the Result

You can slice data into finer and finer subgroups until you find one slice supporting a desired narrative. That is **cherry-picking / multiple comparisons** risk. Define meaningful segments and target rules **before** inspecting KPIs, separating exploratory analysis from confirmed findings.

## 6. Designing a KPI Suite That Prevents Misinterpretation

At minimum, a dashboard should place these figures **side by side**:

| Metric | BASE | CURRENT | Notes |
|---|---:|---:|---|
| Expected orders | 1,000 | 1,000 | Per example manifest. |
| Evaluated orders | 1,000 | 1,000 | No `NOT_EVALUATED` in the example. |
| Evaluation coverage | 100% | 100% | `evaluated/expected`. |
| Pooled pass rate | 86% | 63.5% | Outcome under each period's actual mix. |
| DIRECT pass rate | 90% | 95% | +5 percentage pts. |
| LEGACY pass rate | 50% | 60% | +10 percentage pts. |
| DIRECT population share | 90% | 10% | −80 percentage pts. |
| LEGACY population share | 10% | 90% | +80 percentage pts. |
| Macro average of source rates | 70% | 77.5% | Both sources weighted equally. |
| Fixed BASE-mix standardized rate | 86% | 91.5% | Hypothetical/counterfactual figure. |
| Observed pooled delta | — | −22.5 percentage pts | `63.5%−86%`. |
| Within, fixed BASE-mix | — | +5.5 percentage pts | Rate-change component. |
| Mix effect, current rates | — | −28.0 percentage pts | Mix-change component. |

### 6.1. How Should Conclusions Be Written?

**Do not write:**

> "The overall rate fell 22.5%, proving both source systems degraded in quality."

Wrong because **22.5 is percentage points**, not a 22.5% relative decline; meanwhile, both source-level rates **increased**.

**Do not write:**

> "Both sources improved, so CURRENT overall quality reached 91.5%."

Wrong because **91.5% is the rate standardized to BASE mix**, whereas the observed CURRENT pooled rate is still **63.5%**.

**Do write:**

> "Within the fully evaluated population, the overall PASS rate declined from 86% to 63.5% (−22.5 percentage points). However, DIRECT rose from 90% to 95% and LEGACY rose from 50% to 60%. Order mix shifted from 90% DIRECT to 90% LEGACY. Holding BASE mix constant, CURRENT's standardized rate reaches 91.5% (+5.5 percentage points). Verify the cause of the source-share shift before concluding a pipeline defect or business change."

**Bottom line:** report **actual values, group rates, group weights, standardized comparisons, and evidence limits**. Efforts to improve LEGACY remain vital: even though LEGACY's rate improved, it still contributed **360 FAIL orders** in CURRENT—the largest failure count in the dataset.

## 7. PostgreSQL: Reproducing the Paradox and Exact Decomposition

This SQL example **runs standalone** on PostgreSQL; numbers are inline via `VALUES` with no external tables needed. The four rows represent **verified summary groups**, not four individual orders. In production, you must verify that counts come from the expected population at the right grain (Section 8).

### 7.1. Computing Group Rates and Overall Rates

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
),
segment_rates AS (
    SELECT
        period, source_system, expected_n, pass_n,
        expected_n - pass_n AS fail_n,
        pass_n::numeric / NULLIF(expected_n, 0) AS pass_rate,
        expected_n::numeric /
            NULLIF(SUM(expected_n) OVER (PARTITION BY period), 0)
            AS population_weight
    FROM segment_counts
)
SELECT
    period,
    source_system,
    expected_n, pass_n, fail_n,
    ROUND(100 * pass_rate, 2) AS segment_pass_pct,
    ROUND(100 * population_weight, 2) AS segment_share_pct
FROM segment_rates
ORDER BY period, source_system;
```

`segment_pass_pct` must return **90, 50, 95, 60**, while `segment_share_pct` returns **90, 10, 10, 90** in row order above.

Compute the three quantities dashboards frequently conflate:

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
)
SELECT
    period,
    SUM(expected_n) AS total_expected,
    SUM(pass_n) AS total_pass,
    SUM(expected_n - pass_n) AS total_fail,
    ROUND(
        100 * SUM(pass_n)::numeric /
        NULLIF(SUM(expected_n), 0), 2
    ) AS pooled_pass_pct,
    ROUND(
        100 * AVG(pass_n::numeric / NULLIF(expected_n, 0)), 2
    ) AS macro_source_pass_pct
FROM segment_counts
GROUP BY period
ORDER BY period;
```

| Period | Pooled pass | Macro pass | Interpretation |
|---|---:|---:|---|
| BASE | **86.00%** | **70.00%** | DIRECT dominates weight; pooled exceeds macro. |
| CURRENT | **63.50%** | **77.50%** | LEGACY dominates weight; pooled falls below macro. |

**Note:** `AVG(pass_n / expected_n)` here intentionally computes the **macro source average**; it is valid if the dashboard genuinely intends to weight each source equally. What is wrong is calling it `overall_record_pass_pct` or tying this KPI to a per-order denominator.

### 7.2. SQL Decomposing Observed Delta into Within and Mix Effects

When both periods share the **exact same set of positive-count segments**, you can join group rate tables on `source_system` and compute the Section 4 decomposition. The following query **uses INNER JOIN only because this training dataset confirms both sources exist in both periods**.

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
),
rates AS (
    SELECT
        period, source_system,
        pass_n::numeric / NULLIF(expected_n, 0) AS p,
        expected_n::numeric /
            NULLIF(SUM(expected_n) OVER (PARTITION BY period), 0)
            AS w
    FROM segment_counts
),
paired AS (
    SELECT
        b.source_system,
        b.p AS p_base, c.p AS p_current,
        b.w AS w_base, c.w AS w_current
    FROM rates AS b
    JOIN rates AS c
      ON c.source_system = b.source_system
     AND c.period = 'CURRENT'
    WHERE b.period = 'BASE'
),
components AS (
    SELECT
        SUM(w_base * p_base) AS base_pooled,
        SUM(w_current * p_current) AS current_pooled,
        SUM(w_base * p_current) AS current_fixed_base_mix,
        SUM(w_base * (p_current - p_base))
            AS within_base_weight,
        SUM((w_current - w_base) * p_current)
            AS mix_at_current_rates,
        SUM(
            ((w_base + w_current) / 2) *
            (p_current - p_base)
        ) AS symmetric_within,
        SUM(
            (w_current - w_base) *
            ((p_base + p_current) / 2)
        ) AS symmetric_mix
    FROM paired
)
SELECT
    ROUND(100 * base_pooled, 2) AS base_pct,
    ROUND(100 * current_pooled, 2) AS current_pct,
    ROUND(100 * (current_pooled - base_pooled), 2)
        AS observed_delta_pp,
    ROUND(100 * current_fixed_base_mix, 2)
        AS current_standardized_pct,
    ROUND(100 * within_base_weight, 2)
        AS within_fixed_base_pp,
    ROUND(100 * mix_at_current_rates, 2)
        AS mix_current_rates_pp,
    ROUND(100 * symmetric_within, 2)
        AS symmetric_within_pp,
    ROUND(100 * symmetric_mix, 2)
        AS symmetric_mix_pp
FROM components;
```

**Expected output, in exact column order:**

| Base | Current | Delta | Current standardized | Within (base weights) | Mix (current rates) | Within symmetric | Mix symmetric |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 86.00% | 63.50% | −22.50 pp | 91.50% | +5.50 pp | −28.00 pp | +7.50 pp | −30.00 pp |

**Never let a `JOIN` hide a new or vanished group:** if CURRENT introduces `PARTNER` or LEGACY drops to zero records, `INNER JOIN` drops that source from decomposition so `paired` weights no longer sum to 1 in one period. In production:

1. Build the **segment union** of BASE and CURRENT via `FULL OUTER JOIN` on versioned taxonomy keys.
2. Report missing/new/retired segments and total weights on both sides.
3. **Never silently set `p_g=0` when a group lacks a denominator.** `weight=0` does not imply rate=0; the rate is undefined.
4. Compute standardized/decomposition figures only on the common-segment set if policy permits while clearly reporting **common-segment coverage**, or use an approved mapping/counterfactual model.
5. Block or emit `NOT_EVALUATED_NO_COMMON_SEGMENT` when the two periods cannot be placed onto a reliable common partition.

### 7.3. Validating Group-Level Properties

In production, before decomposition, verify for every `(period, source_system)`:

- `expected_n` is a non-negative integer with no duplicate groups.
- `pass_n >= 0` and `pass_n <= evaluated_n <= expected_n`.
- `expected_n > 0` if computing a group rate; if 0, keep the group with `rate = NULL`.
- No `NOT_EVALUATED` rows leak into `pass_n`/`fail_n`.
- Sum of `expected_n` across groups equals the expected population of that period.
- Every group has valid version/tenant/source keys without overlap.

If `pass_n > expected_n`, that is an aggregation bug—often caused by JOIN fanout or duplicate counting. Never use `LEAST(pass_n, expected_n)` to mask bad counts, as any downstream decomposition would be untrustworthy.

## 8. PostgreSQL: Building Reports from Expected Records Instead of Counting PASS Alone

The four rows above already had valid `expected_n` and `pass_n`. In real systems, you must derive them from **individual logical orders** and finalized rule-result tables.

### 8.1. Schema and Result Contract

Suppose you have:

```text
dq_expected_orders(
  run_id, period_label, source_system,
  tenant_id, logical_order_id, expected_batch_id
)

dq_amount_validation_results(
  run_id, period_label, source_system,
  tenant_id, logical_order_id,
  rule_id, rule_version, outcome, reason_code
)
```

A row in `dq_expected_orders` must be unique by `(run_id, period_label, source_system, tenant_id, logical_order_id)`. A final validation result must be unique by **that same key + `rule_id`/`rule_version`**. Store retry attempts in a separate history table.

Before evaluation, the system must already identify **which source each order belongs to** in the run. If source is unknown, keep the row in `SOURCE_UNKNOWN` and record `NOT_EVALUATED_SOURCE` instead of deleting it from the expected population.

### 8.2. Deriving Pooled/Segment Counts Without Losing Unevaluated Rows

```sql
WITH expected AS (
    SELECT
        run_id, period_label, source_system,
        tenant_id, logical_order_id
    FROM dq_expected_orders
    WHERE run_id = :run_id
      AND period_label IN ('BASE','CURRENT')
),
result_final AS (
    SELECT
        run_id, period_label, source_system,
        tenant_id, logical_order_id, outcome
    FROM dq_amount_validation_results
    WHERE run_id = :run_id
      AND rule_id = 'DQ-SALE-AMOUNT-VALIDITY'
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.period_label, e.source_system, e.tenant_id,
        e.logical_order_id, r.outcome
    FROM expected AS e
    LEFT JOIN result_final AS r
      ON r.run_id = e.run_id
     AND r.period_label = e.period_label
     AND r.source_system = e.source_system
     AND r.tenant_id = e.tenant_id
     AND r.logical_order_id = e.logical_order_id
),
counts AS (
    SELECT
        period_label, source_system,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) AS pass_n,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
        ) AS not_evaluated_n
    FROM joined
    GROUP BY period_label, source_system
)
SELECT
    period_label, source_system,
    expected_n, pass_n, fail_n, not_evaluated_n,
    pass_n + fail_n AS evaluated_n,
    ROUND(
        100 * pass_n::numeric / NULLIF(pass_n + fail_n, 0),
        2
    ) AS pass_rate_among_evaluated_pct,
    ROUND(
        100 * (pass_n + fail_n)::numeric / NULLIF(expected_n, 0),
        2
    ) AS evaluation_coverage_pct,
    ROUND(
        100 * pass_n::numeric / NULLIF(expected_n, 0),
        2
    ) AS confirmed_pass_among_expected_pct
FROM counts
ORDER BY period_label, source_system;
```

**The last three columns are not synonymous:**

- `pass_rate_among_evaluated_pct` measures only events that received a PASS/FAIL verdict. When coverage is low, this metric can look artificially rosy due to **selection bias**.
- `evaluation_coverage_pct` reports how much of the expected population was evaluated; it says nothing about pass vs. fail.
- `confirmed_pass_among_expected_pct` is the **confirmed PASS** share within the expected population—**not an assertion that unarrived rows are FAIL**. `NOT_EVALUATED` records remain undetermined.

For example, if a source expects **1,000** orders, evaluates only **800**, and observes **760 PASS** and **40 FAIL**:

\[
\mathrm{PassAmongEvaluated}=760/800=95\%.
\]

\[
\mathrm{EvaluationCoverage}=800/1000=80\%.
\]

\[
\mathrm{ConfirmedPassAmongExpected}=760/1000=76\%.
\]

Neither claim "95% across all 1,000 orders passed" nor assert "24% of orders failed". The **200 unevaluated orders** are unverified; investigate source presence/timeliness.

### 8.3. Why `INNER JOIN` Frequently Tells a False Story

```sql
-- WRONG: expected orders without results silently disappear.
SELECT
    e.source_system,
    COUNT(*) AS looks_like_all_orders
FROM dq_expected_orders AS e
INNER JOIN dq_amount_validation_results AS r
  ON r.run_id = e.run_id
 AND r.logical_order_id = e.logical_order_id
WHERE e.run_id = :run_id
  AND r.outcome = 'PASS'
GROUP BY e.source_system;
```

This buggy query also omits `period_label`, `tenant_id`, `source_system`, and rule version in the JOIN, risking **cross-joining periods or tenants** so PASS counts exceed the population. It also drops all FAILs and missing expected orders. Always join on the complete grain key and `LEFT JOIN` expected → final result as in the clean example.

**Another anti-pattern:** `COUNT(outcome='PASS')` in PostgreSQL counts both Boolean `TRUE` and `FALSE` because neither is NULL. Always use `COUNT(*) FILTER (WHERE outcome='PASS')` or `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### 8.4. Checking Key Uniqueness Before Trusting Any Rate

```sql
-- Expected key must be unique within run/period/source/tenant.
SELECT
    run_id, period_label, source_system, tenant_id,
    logical_order_id, COUNT(*) AS duplicates
FROM dq_expected_orders
WHERE run_id = :run_id
GROUP BY
    run_id, period_label, source_system,
    tenant_id, logical_order_id
HAVING COUNT(*) > 1;

-- Final result must also have exactly one row per rule version.
SELECT
    run_id, period_label, source_system, tenant_id,
    logical_order_id, rule_id, rule_version,
    COUNT(*) AS duplicate_results
FROM dq_amount_validation_results
WHERE run_id = :run_id
GROUP BY
    run_id, period_label, source_system, tenant_id,
    logical_order_id, rule_id, rule_version
HAVING COUNT(*) > 1;
```

These two queries do not specifically catch **null/blank keys**; add completeness and domain checks. A null `logical_order_id` must never collapse all null rows into one logical order. Publish official KPIs and decompositions only after preflight checks PASS.

### 8.5. Handling New Segments or Zero-Row Segments

A group like `source_system=PARTNER` might appear in CURRENT while absent in BASE. Selecting only sources present in both periods shrinks total orders silently. You must:

1. Maintain a **valid taxonomy** with effective dates; distinguish `NEW_SEGMENT` from `INVALID_SOURCE_CODE`.
2. Build a **segment universe** table from the taxonomy and `CROSS JOIN` with both periods to represent zero-count sources explicitly.
3. Record `expected_n=0` and `pass_rate=NULL` for empty populations; never force `0/0` to 0%.
4. Report the new-source share alongside common-segment coverage.
5. Withhold full-set standardization if required group rates are missing; optionally initiate a new baseline-definition workflow.

In real-time contexts, if a new source launches mid-period, record its effective timestamp and cutover mark; never compare 30 current minutes of a new source directly against 24 baseline hours without accounting for time exposure.

## 9. Java 17: Validating Counts and Reproducible Group Decomposition

Once counts are aggregated by `(period, source_system)`, Java can compute KPIs and enforce invariants prior to release. The example below deliberately:

- Uses `BigDecimal` for rates and percentage points, avoiding `double` rounding surprises on display.
- Tracks `passed`, `failed`, and `notEvaluated` per source.
- Refuses to compute "complete-data" decompositions if `NOT_EVALUATED` remains; throws an **eligibility** exception so orchestration records `NOT_EVALUATED_COVERAGE`.
- Enforces **identical segment sets** across both periods instead of silently dropping added/vanished groups.
- Computes pooled, macro, fixed-mix, and symmetric decomposition; outputs are ordered by source key so results do not depend on input order.

**Known limitation:** the Java record accepts **already-verified summary counts** and cannot detect whether raw/expected counts are right. Data profiling, manifest reconciliation, source taxonomy, and deduplication must happen upstream.

### 9.1. Java 17 Analyzer

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class GroupMixQualityAnalyzer {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal TWO = new BigDecimal("2");
    private static final BigDecimal HUNDRED = new BigDecimal("100");

    public record GroupCounts(
        String period,
        String source,
        long expected,
        long passed,
        long failed,
        long notEvaluated
    ) {}

    public record GroupComparison(
        String source,
        BigDecimal baseRate,
        BigDecimal currentRate,
        BigDecimal baseWeight,
        BigDecimal currentWeight
    ) {}

    public record Report(
        List<GroupComparison> groups,
        long baseExpected,
        long currentExpected,
        BigDecimal basePooled,
        BigDecimal currentPooled,
        BigDecimal baseMacro,
        BigDecimal currentMacro,
        BigDecimal currentFixedBaseMix,
        BigDecimal withinFixedBaseMix,
        BigDecimal mixAtCurrentRates,
        BigDecimal symmetricWithin,
        BigDecimal symmetricMix
    ) {
        public BigDecimal observedDelta() {
            return currentPooled.subtract(basePooled);
        }
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        if (denominator <= 0) {
            throw new IllegalArgumentException(
                "NOT_EVALUATED_ZERO_DENOMINATOR");
        }
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator), MC);
    }

    private static Map<String, GroupCounts> index(
        List<GroupCounts> rows, String period
    ) {
        Map<String, GroupCounts> result = new HashMap<>();
        for (GroupCounts g : rows) {
            Objects.requireNonNull(g);
            if (!period.equals(g.period())) continue;
            if (g.source() == null || g.source().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing source: not eligible for mix analysis");
            }
            if (g.expected() <= 0
                    || g.passed() < 0 || g.failed() < 0
                    || g.notEvaluated() < 0) {
                throw new IllegalArgumentException(
                    "Invalid population counts: " + g.source());
            }
            long assessed = Math.addExact(
                g.passed(), g.failed());
            long accounted = Math.addExact(
                assessed, g.notEvaluated());
            if (accounted != g.expected()) {
                throw new IllegalArgumentException(
                    "PASS+FAIL+NOT_EVALUATED != EXPECTED");
            }
            if (g.notEvaluated() != 0) {
                throw new IllegalStateException(
                    "NOT_EVALUATED_COVERAGE: " + period
                    + " / " + g.source());
            }
            if (result.putIfAbsent(g.source(), g) != null) {
                throw new IllegalArgumentException(
                    "Duplicate period/source summary");
            }
        }
        return result;
    }

    private static long total(Map<String, GroupCounts> groups) {
        long sum = 0;
        for (GroupCounts g : groups.values()) {
            sum = Math.addExact(sum, g.expected());
        }
        return sum;
    }

    public static Report analyze(List<GroupCounts> sourceCounts) {
        Objects.requireNonNull(sourceCounts);
        if (sourceCounts.isEmpty()) {
            throw new IllegalArgumentException("No groups");
        }
        for (GroupCounts g : sourceCounts) {
            if (!("BASE".equals(g.period())
                    || "CURRENT".equals(g.period()))) {
                throw new IllegalArgumentException(
                    "Unknown period in summary");
            }
        }

        Map<String, GroupCounts> base = index(sourceCounts, "BASE");
        Map<String, GroupCounts> current = index(sourceCounts, "CURRENT");
        if (base.isEmpty() || current.isEmpty()
                || !base.keySet().equals(current.keySet())) {
            throw new IllegalStateException(
                "NOT_EVALUATED_SEGMENT_SET_CHANGED");
        }

        long baseTotal = total(base);
        long currentTotal = total(current);
        List<GroupComparison> groups = new ArrayList<>();

        BigDecimal pooledBase = BigDecimal.ZERO;
        BigDecimal pooledCurrent = BigDecimal.ZERO;
        BigDecimal macroBaseSum = BigDecimal.ZERO;
        BigDecimal macroCurrentSum = BigDecimal.ZERO;
        BigDecimal standardizedCurrent = BigDecimal.ZERO;
        BigDecimal withinBase = BigDecimal.ZERO;
        BigDecimal mixCurrentRates = BigDecimal.ZERO;
        BigDecimal symmetricWithin = BigDecimal.ZERO;
        BigDecimal symmetricMix = BigDecimal.ZERO;

        // TreeSet keeps group ordering stable even if inputs are shuffled.
        Set<String> sources = new TreeSet<>(base.keySet());
        for (String source : sources) {
            GroupCounts b = base.get(source);
            GroupCounts c = current.get(source);
            BigDecimal pb = ratio(b.passed(), b.expected());
            BigDecimal pc = ratio(c.passed(), c.expected());
            BigDecimal wb = ratio(b.expected(), baseTotal);
            BigDecimal wc = ratio(c.expected(), currentTotal);

            groups.add(new GroupComparison(source, pb, pc, wb, wc));
            pooledBase = pooledBase.add(wb.multiply(pb, MC));
            pooledCurrent = pooledCurrent.add(wc.multiply(pc, MC));
            macroBaseSum = macroBaseSum.add(pb);
            macroCurrentSum = macroCurrentSum.add(pc);

            standardizedCurrent = standardizedCurrent.add(
                wb.multiply(pc, MC));
            BigDecimal deltaP = pc.subtract(pb);
            BigDecimal deltaW = wc.subtract(wb);

            withinBase = withinBase.add(
                wb.multiply(deltaP, MC));
            mixCurrentRates = mixCurrentRates.add(
                deltaW.multiply(pc, MC));

            BigDecimal avgWeight = wb.add(wc)
                .divide(TWO, MC);
            BigDecimal avgRate = pb.add(pc)
                .divide(TWO, MC);
            symmetricWithin = symmetricWithin.add(
                avgWeight.multiply(deltaP, MC));
            symmetricMix = symmetricMix.add(
                deltaW.multiply(avgRate, MC));
        }

        BigDecimal sourceCount = BigDecimal.valueOf(groups.size());
        return new Report(
            List.copyOf(groups), baseTotal, currentTotal,
            pooledBase, pooledCurrent,
            macroBaseSum.divide(sourceCount, MC),
            macroCurrentSum.divide(sourceCount, MC),
            standardizedCurrent,
            withinBase, mixCurrentRates,
            symmetricWithin, symmetricMix);
    }

    // Format fraction x100 as percentage and deltas in percentage points.
    public static String pct(BigDecimal fraction) {
        return fraction.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP) + "%";
    }

    public static String percentagePoints(BigDecimal delta) {
        return delta.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP) + " pp";
    }
}
```

### 9.2. Reconciling Against the Same Four Groups

```java
import java.util.List;

class GroupMixQualityDemo {
    public static void main(String[] args) {
        var groups = List.of(
            new GroupMixQualityAnalyzer.GroupCounts(
                "BASE", "DIRECT", 900, 810, 90, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "BASE", "LEGACY", 100, 50, 50, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "CURRENT", "DIRECT", 100, 95, 5, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "CURRENT", "LEGACY", 900, 540, 360, 0)
        );
        var report = GroupMixQualityAnalyzer.analyze(groups);

        System.out.println(
            GroupMixQualityAnalyzer.pct(report.basePooled()));
        // 86.00%
        System.out.println(
            GroupMixQualityAnalyzer.pct(report.currentPooled()));
        // 63.50%
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.observedDelta()));
        // -22.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.pct(
                report.currentFixedBaseMix()));
        // 91.50%
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.withinFixedBaseMix()));
        // 5.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.mixAtCurrentRates()));
        // -28.00 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.symmetricWithin()));
        // 7.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.symmetricMix()));
        // -30.00 pp

        for (var g : report.groups()) {
            System.out.println(
                g.source() + ": BASE="
                + GroupMixQualityAnalyzer.pct(g.baseRate())
                + ", CURRENT="
                + GroupMixQualityAnalyzer.pct(g.currentRate()));
        }
    }
}
```

### 9.3. Required Tests Before Production Use

| Test | Expected Result |
|---|---|
| Shuffle the four `GroupCounts`. | Numeric results and group order remain identical. |
| Change CURRENT LEGACY from `passed=540` to 550 and `failed=350`. | CURRENT LEGACY rate rises to `550/900`; all decomposition outputs recompute accurately. |
| One group has `pass_n > expected_n`. | **Reject** the counts; never silently clamp the result. |
| One group has `notEvaluated > 0`. | `NOT_EVALUATED_COVERAGE`; requires a separate partial/coverage dashboard. |
| Add source `PARTNER` only in CURRENT. | `NOT_EVALUATED_SEGMENT_SET_CHANGED`; never drop the group silently. |
| Remove all DIRECT rows in CURRENT. | Never compute DIRECT rate from `0/0`; requires vanished-segment handling. |
| Two rows for `CURRENT/LEGACY`. | Reject duplicate group; prevent double-counting the source. |
| Reorder groups while keeping counts fixed. | Identical output; no arbitrary `min/max`. |
| Change `rule_version` between periods without mapping. | **Block in orchestration**; Java cannot infer semantic changes on its own. |
| Store `0.055` under label `5.5% change`. | Wrong unit if representing a rate difference; present as **+5.5 percentage points**. |

### 9.4. Limitations of the Analyzer

1. The Java program deliberately requires **full expected populations and matching source sets** so results match the SQL example one-for-one. A real pipeline can report provisional pooled/coverage metrics for incomplete batches, but **must not publish full decompositions** across missing portions.
2. `GroupCounts` does not carry `tenant_id`, cutoff, or taxonomy version because the example uses a single tenant and one locked policy. Production must place those scope/version fields in group keys, output metadata, and compatibility checks.
3. Using `BigDecimal` does not verify upstream sources. If `expected`/`passed` come from a multiplying JOIN or an incomplete manifest, the math remains accurate on wrong inputs.
4. Decomposition numbers are **descriptive algebra**; they do not permit concluding how many KPI percentage points were *caused* by a behavior or policy change without a proper causal design.
5. In tiny groups, moving from `1/2` to `2/2` jumps 50 percentage points from a single event. Always report **counts and confidence/uncertainty**, never percentages alone.

## 10. Diagnosing Mix Shifts Instead of Guessing Causes from Totals

### 10.1. Measure Source Mix Directly First

DIRECT/LEGACY shares across both periods:

```text
BASE:     DIRECT 0.90 | LEGACY 0.10
CURRENT:  DIRECT 0.10 | LEGACY 0.90
```

**Total Variation Distance (TVD)** distribution shift across the two groups:

\[
\mathrm{TVD}_{source}
=\frac12(|0.90-0.10|+|0.10-0.90|)
=\boxed{0.80}.
\]

This is a **massive mix shift in the example**, explaining why decomposition is needed before declaring "every source degraded." However, **TVD = 0.80 does not prove** the mix shifted due to a business change; it could equally result from missing DIRECT events, source renaming, LEGACY duplication, scope changes, or batch failures.

Check systematically:

1. **Population counts:** are all expected logical orders present per source?
2. **Source watermarks:** do sources share completeness across event time, ingestion time, and SLA?
3. **Taxonomy/version:** did any source code get renamed, merged, or split mid-period?
4. **Source/event IDs:** are there retries, CDC revisions, or multiple receipts per order?
5. **Business scope:** are you counting the exact same event type, tenant, currency, product portfolio, and region?
6. **Seasonality:** do both periods cover matching business calendars, weekdays, holidays, campaigns, and operating windows?
7. **Downstream filters:** did a new filter drop one order type, or did a JOIN drop/multiply a group?

### 10.2. When KPI Changes Without a Mix Shift

If source mix stays fixed at `w_B=w_C`, the mix effect is 0. Then:

\[
R_C-R_B=\sum_g w_g(p_{g,C}-p_{g,B}).
\]

This is easier to interpret as a **within-group rate change**, yet it still does not prove root cause automatically. For example, product mix inside DIRECT might have shifted, so DIRECT's improved rate does not necessarily stem from a DQ rule fix. Drill down deeper when business grounds warrant it.

### 10.3. When Overall KPI Stays Flat While Internal Defects Occur

A period can exhibit:

- DIRECT dropping in quality;
- LEGACY rising in quality;
- The two group weights shifting in an offsetting direction;
- Overall pooled rate **remaining unchanged**.

If a quality gate only alerts when the pooled rate crosses a threshold, it misses a severely degrading subgroup. Therefore, enforce **both overall thresholds and per-source thresholds** alongside minimum sample requirements. A distribution change need not move the mean, and an unchanged mean does not imply stable subgroups.

### 10.4. Multi-Level Stratification — Simpson’s Paradox Can Recur

Even when both DIRECT and LEGACY improve, further dimensions exist inside each source:

- `tenant_id` or customer;
- `country/region` and timezone;
- Sales `channel`;
- `product_family` and new/old SKUs;
- `event_type` (SALE/REFUND);
- `account_age` or signup cohort;
- `schema_version` and `source_release`.

For instance, DIRECT's pass rate might rise because its order mix shifted from hard-to-validate products to easy-to-validate ones. Concluding "DIRECT improved its processing quality" can still be wrong without stratifying by product type or time.

**Do not stratify endlessly:** smaller groups run out of sample size, fluctuate wildly, and create slicing bias risks. Choose segments from **causal context and system design**, declare slices upfront, and report uncertainty.

### 10.5. Correlation, Confounding, and Causality

The `+5.5/−28.0 percentage points` decomposition is only **an algebraic identity**:

- It describes what happens when holding `w_B` fixed while updating `p_g`, then switching to `w_C`.
- It does **not** prove that routing orders to LEGACY **caused** an exact 28 percentage-point quality drop.
- Source mix may be driven by product type, workflow, time, region, customer segment, and record risk. Those factors influence both mix and pass rates simultaneously.

If the goal is a **policy decision** ("Does shifting traffic to LEGACY lower quality?"), you need experimental designs, matched comparison groups, or causal methods with explicit assumptions. Never convert a descriptive DQ report into proof of business-strategy impact.

## 11. Quality Gates: Block Real Defects, Not Every Mix Shift

### 11.1. Three Independent Conclusion Layers

| Layer | Illustrative Values | Question |
|---|---|---|
| **Input/data readiness** | `PASS, FAIL, NOT_EVALUATED` | Does the snapshot have complete expected records, valid schema/rules, and right grain for assessment? |
| **Metric signal** | `POOLED_DROP, WITHIN_IMPROVEMENT, MIX_SHIFT, NOT_FLAGGED` | How are overall rate, individual sources, and weights shifting? |
| **Business disposition** | `VERIFIED_BUSINESS_SHIFT, PIPELINE_DEFECT, REVIEW_PENDING, INCONCLUSIVE` | What cause does the evidence support? |

In the main example:

- `input_readiness = PASS` assuming all 1,000 orders per period were evaluable.
- `pooled_signal = DROP_22_5_PP`, `within_direct=IMPROVED`, `within_legacy=IMPROVED`.
- `mix_signal = SHIFT_TO_LEGACY`, TVD on source weights = **0.80**.
- `business_disposition` **cannot be settled from the numbers table alone**; requires verifying manifest, source mix, and business changes.

**There is no contradiction** when pooled rate falls below a business threshold while each source's rate increases: one metric measures **present risk in the current data**, while the other tracks **group-level capability change**.

### 11.2. Controlled Response Matrix

| Situation | Recommended Decision | Required Evidence |
|---|---|---|
| Current is missing DIRECT source, incomplete manifest, low coverage. | `NOT_EVALUATED / HOLD` before issuing drift conclusions. | Expected IDs, partition status, watermark, and SLA. |
| Every source improves, pooled drops due to confirmed business mix shift. | `ALLOW + WATCH` or impact-tiered restriction; **never delete the pooled alert**. | Source releases, traffic-migration plan, absolute FAIL counts. |
| DIRECT rate drops sharply even with steady pooled rate. | Alert on DIRECT group, prioritize investigation. | Source contract, sample count, attribute failure reasons. |
| Duplicate event IDs/record cloning inflate LEGACY share. | `BLOCK/QUARANTINE` affected portion, fix deduplication. | Raw event IDs, payload fingerprints, source version. |
| Unmapped rename LEGACY→PARTNER_OLD. | `NOT_EVALUATED_TAXONOMY_MISMATCH`. | Mapping table, taxonomy version/effective date. |
| A new group has 1 event and 100% pass rate. | Do not claim perfect quality or include in standardization. | Minimum sample count, common-segment coverage. |
| Pooled and all groups rise, yet financial risk shows one severe FAIL. | Dedicated rule severity can still block a record/partition. | Specific defect, blast radius, monetary exposure, and consumers. |

### 11.3. Never Ignore Record-Level Severity

`PASS rate` weights all records equally; **it does not measure monetary value at risk**. A source with 1% FAIL where those FAILs are high-value financial vouchers can cause far greater harm than a source with 20% FAIL on tiny transactions.

Alongside pass rates, consider computing:

- `affected_amount` and `affected_amount_share` across FAIL records when amounts are valid and using amount does not introduce bias.
- `critical_failure_count` by rule severity.
- `consumer_impact`: which source feeds payments, accounting, access control, or critical reporting?
- `age_of_unresolved_records` and `review_backlog` when records remain unevaluated.

Never secretly change the definition of pooled pass rate to "amount-weighted rate" under the old name. If using a **value-weighted rate**, document denominator, meaning, negative/NULL amounts, currency units, and exception rules; when amounts themselves are corrupted, value weights become unreliable.

## 12. Operational Workflow for Investigating Conflicting KPIs

```mermaid
flowchart TD
    A["Pooled KPI changes / dashboard alerts"] --> B["Verify expected, evaluated, and cutoffs"]
    B --> C{"Coverage, rule version, grain valid?"}
    C -->|No| D["NOT_EVALUATED + fix source/JOIN/snapshot"]
    C -->|Yes| E["Compute pass rate + source share per period"]
    E --> F["Check Simpson, macro vs pooled"]
    F --> G["Fix reference mix + decompose delta"]
    G --> H["Check source mix drift, new segments, nested groups"]
    H --> I{"Root cause verified?"}
    I -->|Pipeline defect| J["QUARANTINE + fix + replay"]
    I -->|Business change| K["VERIFIED_SHIFT + keep monitoring pooled"]
    I -->|Insufficient| L["REVIEW_PENDING + owner/SLA"]
    D --> M["Metrics, evidence, publish gate"]
    J --> M
    K --> M
    L --> M
```

### 12.1. Step-by-Step Sequence

1. **Lock what result is under discussion:** which rule, which column, at which grain, snapshot, and cutoff?
2. **Count expected/observed/evaluated/not evaluated:** any dropped data, faulty filters, late batches, or partial failures?
3. **Validate key integrity:** duplicates, join fanout, multiple sources claiming one order, or null source codes?
4. **Check rule and taxonomy versions:** are both periods truly compared under the same contract and source definitions?
5. **Compute pooled with the true denominator**, then emit the per-group table showing `expected_n`, `pass_n`, `fail_n`, `coverage`, and `source_share`.
6. **Compare macro/pooled/standardized**, explaining which question each KPI answers.
7. **Decompose delta under an approved convention**, recording the method and weights.
8. **Inspect notable subgroups**, avoiding cherry-picking and tiny groups.
9. **Reconcile business and pipeline sources:** traffic shifts, campaigns, releases, queues, manifests, audit logs.
10. **Set quality-gate verdict**, recording reviewer, scope, severity, and evidence; never massage data to make KPIs look better.
11. **Versioned replay when data/policies change**, preserving prior outputs to explain discrepancies.

### 12.2. Do Not Block Learning by "Prettifying the Dashboard"

Wrong practices:

- Switching the denominator from `expected` to `evaluated` without reporting coverage.
- Filtering LEGACY out of reports so pooled stops dropping.
- Using `AVG(group_rate)` as `overall` without renaming the metric.
- Merging DIRECT/LEGACY into one bucket after noticing Simpson’s paradox.
- Picking whichever source had the highest rate as the "natural" reference without policy approval.
- Updating baseline weights to current weights and still calling it "fixed mix", breaking comparability.
- Deleting groups with `expected_n=0` or `notEvaluated>0` without reporting their absence.
- Picking `MIN/MAX` events on duplicate IDs, or `COUNT(DISTINCT ...)` to mask conflicting payloads under one key.

These shortcuts make numbers look nicer while **eroding data trustworthiness and destroying evidence**.

### 12.3. Data Drift Does Not Equal Concept Drift

In analytical terms, changing source proportions is a **distribution shift in an observed variable** `P(source)`. The conditional rates `P(PASS|source)` in the example also shifted. However:

- Group-mix drift does not prove a causal relationship between source and PASS probability.
- A machine learning model may face covariate/label/concept drift under its own definitions, yet a DQ dashboard of pass counts alone cannot conclude **model concept drift**.
- Evaluating model performance or policy impact requires true labels, proper time alignment, target populations, and appropriate validation methods.

### 12.4. Audit Metadata

```text
run_id / comparison_id / snapshot_base_id / snapshot_current_id
period_base_start/end / period_current_start/end
as_of / knowledge_cutoff / evaluated_at
tenant_id / event_type / source_system / source_taxonomy_version
rule_id / rule_version / expected_manifest_version
logical_grain / dedupe_policy_version / normalization_version
expected_n / observed_n / evaluated_n / not_evaluated_n
pass_n / fail_n / source_share / source_pass_rate
pooled_base / pooled_current / macro_base / macro_current
reference_weight_version / current_fixed_mix_rate
decomposition_method / within_effect_pp / mix_effect_pp
population_mix_tvd / min_sample_count / threshold_version
quality_gate / business_disposition / evidence_reference
owner / reviewer / reviewed_at / replay_parent_run
```

Restrict access to raw identifiers and sensitive fields; publish group figures only after checking re-identification risk in very small groups. Do not retain PII indefinitely merely in the name of auditing.

### 12.5. Reproduce vs. Re-Evaluate

**Reproduce**: freeze the raw snapshot/manifest, taxonomy, rule version, cutoff, deduplication, denominators, and `reference_weight_version` to recreate the exact figures of a reported run.

**Re-evaluate**: when DIRECT delivers an additional partition, LEGACY receives corrections, taxonomy updates are approved, or a new target business mix is approved, create a **new run**. Store:

- Pre- and post-change distributions/rates;
- Reasons why `expected_n`, `pass_n`, or `segment weights` changed;
- Differences stemming from added data vs. rule definition changes;
- Which reports/consumers require backfilling and how to explain prior figures.

Never silently overwrite historical runs so history looks as if "no alert ever happened".

## 13. Practice Exercises: Avoiding Wrong Conclusions from Aggregate KPIs

These exercises use the four-group table in Section 1. These are **synthetic figures** with a complete 1,000 logical orders per period, identical validity rule and source taxonomy, and zero `NOT_EVALUATED` unless modified by the prompt. Learners should state **formulas, numerators/denominators, percentage vs. percentage-point units, and interpretations**.

### Exercise 1 — Recomputing Four Rates and Identifying the Paradox

1. Compute FAIL counts for DIRECT and LEGACY in each period.
2. Compute BASE/CURRENT pooled pass rates from `SUM(pass_n)/SUM(expected_n)`.
3. Compute the macro average from DIRECT/LEGACY rates in each period.
4. Compute each source's rate change in **percentage points**.
5. Compute the pooled rate change in percentage points; what is the **relative** percentage change compared to BASE?
6. Why is "every source improved, therefore the overall pass rate must rise" a wrong conclusion?
7. If a report computes `AVG(source_pass_pct)` and labels it `pass_rate_all_orders`, should you rename the metric or change the formula?

### Exercise 2 — Fixing Weights and Decomposing

1. Compute DIRECT/LEGACY order weights in each period.
2. Use BASE shares as fixed weights; compute CURRENT standardized rate and delta vs. BASE.
3. Decompose observed delta into within-group effect at BASE weights and mix effect at CURRENT rates.
4. Compute the symmetric decomposition using average weights and average rates.
5. Apply **CURRENT weights** to both periods; compute BASE rate under CURRENT mix and CURRENT's difference relative to it.
6. Explain why the two decompositions produce different components yet equal total deltas.
7. Can you conclude that the source shift **caused** the entire mix effect in a causal sense?

### Exercise 3 — Reading Source Tables and Operational Conclusions

1. A report states: "LEGACY improved because PASS jumped from 50 to 540, a 980% increase." Why does this misrepresent rate-based quality?
2. Another report states: "CURRENT quality is 91.5%." What qualifying condition is missing from that sentence?
3. Use **two sentences** to state both the observed and standardized results without misleading readers.
4. If the consumer cares about **actual FAIL volume needing remediation**, which metric should be watched alongside within-group improvement?
5. If the business approved moving 800 orders from DIRECT to LEGACY, should all pooled-rate alerts be turned off because the mix shift is valid?
6. If the primary objective is **reducing defects with financial exposure**, is order-count PASS rate sufficient to prioritize every case?

### Exercise 4 — PostgreSQL and Java 17

1. Run the `segment_counts` SQL in Section 7.1. Why does `AVG(pass_n::numeric/expected_n)` differ from `SUM(pass_n)/SUM(expected_n)`?
2. Run the decomposition SQL in Section 7.2; verify `+5.5 + (−28.0) = −22.5` and `+7.5 + (−30.0) = −22.5`.
3. Reverse the input order of the four `GroupCounts` in Java. Does the output change?
4. Add `CURRENT/PARTNER expected=10, passed=10, failed=0`, with no PARTNER in BASE. What must Java report, and why?
5. Insert a duplicate `CURRENT/LEGACY` row in the counts table. Is using `DISTINCT` allowed to "clean" the error?
6. Run the `dq_expected_orders` aggregation when some events lack a final result. Are they dropped from the `expected_n` denominator?
7. Write a `HAVING` query detecting sources with more than one final result on the same `(run_id, period, tenant, logical_order_id, rule_id, rule_version)`.

### Exercise 5 — Denominators, Coverage, and Selective Missingness

A source has:

```text
Expected logical orders:         1,000
Observed logical orders:           800
PASS among evaluated:             760
FAIL among evaluated:              40
NOT_EVALUATED or missing:         200
```

1. Compute `pass_rate_among_evaluated`, `evaluation_coverage`, and `confirmed_pass_among_expected`.
2. Can you write "95% of all 1,000 orders passed"?
3. If all 200 missing orders are high-value LEGACY orders, how might the observed pass rate be biased?
4. Suppose all 200 eventually arrive and PASS; what becomes the final pooled pass rate? What if all 200 FAIL?
5. Can you describe the 200 unevaluated orders as "200 amount-validation defects"?
6. If observed event count equals expected count yet IDs mismatch, is completeness guaranteed to PASS?
7. Under what conditions does an `INNER JOIN` query make quality appear to rise even while the source is losing data?

### Exercise 6 — New Segments, Overlapping Groups, and Sample Bias

1. CURRENT adds source `PARTNER`, absent in BASE. Why can you not assign `p_{PARTNER,BASE}=0` to compute decomposition?
2. An order carries both `DIGITAL` and `GIFT` categories in a many-to-many table; if counted in both groups, how does `SUM(group_n)` fail?
3. A source has only 2 orders, both PASS. Should its `100%` be cited to claim it is more reliable than a source with 950/1,000 PASS?
4. Selecting only groups whose pass rate increased to prove "the system improved" creates what methodological risk?
5. If every source-level group improves, can a `(source, product_type)` subgroup still decline? Why?
6. To distinguish **business mix shift** from **pipeline defect**, what evidence is needed across manifests, mappings, watermarks, and business processes?

### Exercise 7 — Designing Dashboards and Quality Gates

Propose a `dq_quality_mix_comparisons` table keyed by `(run_id, rule_id, rule_version, segment_taxonomy_version, decomposition_version)` along with a detail table `dq_quality_mix_segments`. Answer:

1. List at least 12 metadata fields needed to reproduce results.
2. Design alerts for **pooled rate drop**, **single-group drop**, **population share drift**, and **low coverage**.
3. Which conditions return `NOT_EVALUATED` instead of `PASS`/`NO_DRIFT`?
4. Should a business-confirmed valid source change be erased from drift metrics?
5. When fixing source mapping or ingesting late partitions, how do you preserve pre- and post-fix run history?
6. Draft an executive summary avoiding two errors: equating percentage points with relative percent, and asserting causality without evidence.

## 14. Answers and Worked Solutions

### 14.1. Exercise 1 — Source Rates and Overall Rate

| Period/Source | PASS | FAIL | Total | Rate |
|---|---:|---:|---:|---:|
| BASE/DIRECT | 810 | 90 | 900 | 90% |
| BASE/LEGACY | 50 | 50 | 100 | 50% |
| CURRENT/DIRECT | 95 | 5 | 100 | 95% |
| CURRENT/LEGACY | 540 | 360 | 900 | 60% |

Pooled `86% → 63.5%`, change **−22.5 percentage points**. Macro `70% → 77.5%`, change **+7.5 percentage points**. Within each source: DIRECT **+5**, LEGACY **+10 percentage points**.

**Relative** change in pooled rate vs. BASE:

\[
\frac{63.5\%-86\%}{86\%}
\approx -26.16\%.
\]

Thus "dropped 22.5%" is **ambiguous/wrong in units** if referring to the rate difference; accurate wording is "dropped **22.5 percentage points**" or "dropped roughly **26.16% relative** to the initial 86%."

Macro is not wrong if the metric is the source-level average, but must never be labeled as the rate across all orders. BASE mix is dominated by DIRECT, whereas CURRENT is dominated by LEGACY; subgroup trends and the pooled trend can move in opposite directions.

### 14.2. Exercise 2 — Standardization and Decomposition

BASE weights: `DIRECT=0.90`, `LEGACY=0.10`. CURRENT: `DIRECT=0.10`, `LEGACY=0.90`.

```text
Observed BASE pooled:                 86.0%
Observed CURRENT pooled:              63.5%
Observed delta:                      -22.5 percentage pts

CURRENT under BASE weights:           91.5%
Within holding BASE weights:          +5.5 percentage pts
Mix at CURRENT rates:                -28.0 percentage pts
Total:                               -22.5 percentage pts

Symmetric:
Within symmetric:                     +7.5 percentage pts
Mix symmetric:                       -30.0 percentage pts
Total:                               -22.5 percentage pts
```

If holding CURRENT weights when computing BASE:

\[
R_{B\mid w_C}
=0.10(0.90)+0.90(0.50)
=0.54=54\%.
\]

CURRENT stays 63.5% ⇒ **within effect under CURRENT mix = +9.5 percentage points**. Shifting weights first lowers BASE from 86% to 54% (**mix effect −32.0 percentage points**), then raising group rates moves from 54% to 63.5% (**+9.5 percentage points**). Total remains `−32+9.5=−22.5`.

Symmetric decomposition splits the interaction between mix and rate changes evenly: within is average `(+5.5, +9.5)=+7.5`, mix is average `(−28, −32)=−30`. This is an **allocation convention**, not causal proof.

### 14.3. Exercise 3 — Accurate Reporting Language

LEGACY's PASS count grew `50→540` mainly because LEGACY order volume grew `100→900`; rate-based quality rose **50%→60%**, not "a 980% quality improvement". Actual CURRENT only has **635/1000 = 63.5%** PASS, whereas **91.5%** is a **counterfactual rate under fixed BASE mix**.

An accurate statement reads:

> "The overall pass rate declined from 86% to 63.5% (−22.5 percentage points), even though DIRECT rose 5 percentage points and LEGACY rose 10 percentage points. LEGACY share increased from 10% to 90%; holding BASE mix fixed, CURRENT's pass rate would be 91.5%. Reconcile the source-share shift against manifests and business plans before concluding root cause."

In CURRENT, **LEGACY has 360 FAILs**, and DIRECT has **5 FAILs**. If consumers care about failure remediation load, track FAIL counts, severity, monetary impact, and backlog age. A verified business mix shift **does not eliminate** the operational risk of a low pooled rate. Order-count rate alone also cannot prioritize high-value financial documents; dedicated severity rules and impact metrics are needed.

### 14.4. Exercise 4 — SQL and Java

- SQL returns pooled BASE **86.00%**, CURRENT **63.50%**; macro BASE **70.00%**, CURRENT **77.50%**. `AVG` weights both sources equally, whereas `SUM(PASS)/SUM(expected)` weights every order equally.
- Fixed BASE decomposition: `+5.50−28.00=−22.50`. Symmetric: `+7.50−30.00=−22.50`.
- Shuffling input order leaves Java unchanged thanks to key indexing and `TreeSet` sorting.
- PARTNER only in CURRENT: Java throws `NOT_EVALUATED_SEGMENT_SET_CHANGED`; cannot invent a BASE PARTNER rate without a denominator.
- Duplicate groups must fail preflight checks; never use `DISTINCT` if two records have conflicting counts.
- `LEFT JOIN` from expected keeps events lacking final verdicts under `NOT_EVALUATED`, preserving the denominator.
- The query checking duplicate final verdicts is `GROUP BY ... HAVING COUNT(*)>1` in Section 8.4; before running, lock source/tenant/period/rule version per contract.

### 14.5. Exercise 5 — Coverage and Bounds on Observed Rates

\[
\mathrm{PassAmongEvaluated}=760/800=95\%.
\]

\[
\mathrm{EvaluationCoverage}=800/1000=80\%.
\]

\[
\mathrm{ConfirmedPassAmongExpected}=760/1000=76\%.
\]

If all **200 unevaluated orders** ultimately PASS, the full 1,000 rate becomes `(760+200)/1000=96%`. If all FAIL, the full population rate becomes `760/1000=76%`. In a simple binary PASS/FAIL model, the final rate lies in **[76%, 96%]**, without assuming any distribution inside that interval lacking evidence.

The 200 missing orders may be non-random (e.g., concentrated in LEGACY or large orders); thus the observed **95%** is not automatically an unbiased estimate for all 1,000 orders. Unarrived orders **must not automatically be counted as amount FAIL**, though source presence/coverage may already violate SLAs. Matching observed vs. expected total counts is also insufficient if the IDs differ.

### 14.6. Exercise 6 — New Groups and Partitioning

With PARTNER absent in BASE, `n_{PARTNER,BASE}=0`, so `p_{PARTNER,BASE}=0/0` is **undefined**. Setting it to 0 fabricates a "0% quality source". You need a new-group standardization policy, common-segment coverage reporting, or `NOT_EVALUATED_NO_REFERENCE`.

An order spanning multiple categories gets counted multiple times if an order-grain metric groups over a many-to-many join. `100%` from 2/2 must be read alongside sample size/uncertainty against `95%` from 950/1,000; never blindly declare one "better". Cherry-picking means selecting favorable slices after seeing results. Subgroups `source×product` can decline even while source-level rates climb because **within-source mix also shifts**. Confirming a business shift requires manifests, watermarks/lateness, taxonomy effective dates, event ID uniqueness, campaigns/source releases, and business evidence.

### 14.7. Exercise 7 — Result Tables and Alerts

Persist at minimum `run_id`, `reference/current_snapshot_id`, `as_of`, `knowledge_cutoff`, `rule_id`, `rule_version`, `source_taxonomy_version`, per-group `expected/evaluated/pass/fail/not_evaluated_n`, `source_weights`, `pooled/macro/standardized`, `reference_weight_version`, `decomposition_method`, `within/mix_effect_pp`, `owner`, and `business_disposition`.

Alerts should be **separated**:

1. `POOLED_PASS_DROP` with delta and actual FAIL counts.
2. `SEGMENT_PASS_DROP` with `min_sample_n`, specific source, and severity.
3. `SEGMENT_MIX_DRIFT` showing weight shifts, e.g., the example's TVD = 0.80.
4. `LOW_EVALUATION_COVERAGE` or `SNAPSHOT_INCOMPLETE` by expected population, source, and cutoff.
5. `REVIEW_OVER_SLA` when drift root cause remains unverified by the owner.

Return `NOT_EVALUATED` on unresolved expected/observed mismatches, unfinalized snapshots, new groups lacking references, mismatched taxonomy/rule versions, duplicates, or insufficient samples. Valid business shifts remain logged as **confirmed mix drift** without erasing history. After corrections or late arrivals, emit a new run linked via `replay_parent_run`, keeping pre- and post-values and rationales.

## 15. Implementation Checklist to Prevent Misleading Aggregate Conclusions

1. **Lock the KPI question:** record-level rate, source average, or standardized rate under a fixed reference mix?
2. **Document exact grain:** logical event/order, version, source, tenant, rule, and snapshot.
3. **Separate populations:** expected, observed, evaluated, PASS, FAIL, NOT_EVALUATED, and NOT_APPLICABLE.
4. **Check completeness:** manifests, batch presence, expected IDs, watermarks, allowed lateness, and cutoffs.
5. **Partition groups cleanly:** no overlap, no dropped nulls, unified taxonomy, no JOIN multiplication.
6. **Protect input integrity:** ID uniqueness, schema, valid amounts/units, rule and source versions.
7. **Compute pooled from total numerator/denominator**, never relabeling macro average as overall.
8. **Always publish counts and group weights** alongside group rates, especially during large mix shifts.
9. **Recognize Simpson’s paradox:** group trends can diverge from pooled trends with zero mathematical contradiction.
10. **Compute standardized comparisons properly:** owner/versioned fixed reference weights, explicitly labeled as counterfactual.
11. **Decompose by fixed convention:** specify reference weights, current rates, or symmetric; components must sum to observed delta.
12. **Never force rate=0 for absent groups:** denominator=0 means insufficient data for that rate.
13. **Assess sample size and uncertainty:** percentages swing wildly in tiny groups.
14. **Stratify deeper purposefully:** source, product, tenant, region, cohort, calendar; avoid cherry-picking.
15. **Do not infer causality from algebra:** dedicated evidence/designs are needed before claiming process changes caused outcomes.
16. **Multi-layer quality gates:** pooled risk, segment degradation, completeness/coverage, and pipeline defects each have distinct rules.
17. **Preserve raw data and lineage:** final outputs carry run/rule/taxonomy/decomposition versions with separate retry attempts.
18. **Reproduce and re-evaluate:** on late data or mapping changes, issue a new comparison while keeping history intact.

**Remember:** An **aggregate KPI** is always a blend of **within-group performance** and **group weights**. When mix shifts, the overall rate can drop even as every group improves, or stay flat while one group collapses. To avoid wrong conclusions, **protect denominators and grain**, report **pooled, group-level, and fixed-mix standardized rates together**, check **coverage**, decompose shifts via versioned methods, and verify causes with evidence. That way, **DATA_QUALITY** goes beyond "computing percentages right" to helping learners explain what the data truly show.

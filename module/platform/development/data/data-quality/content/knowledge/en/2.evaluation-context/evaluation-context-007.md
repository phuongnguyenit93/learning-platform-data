# Segmenting Assessments by Source, Product, and Region

## 1. Why Evaluate Data Quality by Segment?

In a **DATA_QUALITY** system, a table-wide quality rate can look healthy while hiding a serious problem in a single ingestion source, product group, or region. For example, an overall report shows **98%** of order lines arrive on time, yet the online sales channel in one region achieves only **72%**. Looking only at one aggregate figure makes it hard for operations to locate where fixes are needed.

**Segmented data quality assessment** divides a dataset into business-meaningful groups, measures the same set of rules on each group, and compares results in context. Three common segmentation dimensions are:

- **Source:** the originating system such as website, POS, ERP, or partner; sometimes broken down further by API version, ingestion channel, batch, or file type.
- **Product:** SKU code, product family/category, service line, or **data product**. Always state which meaning is used; this lesson uses *merchandise items* as the main example and explains how it applies to data products.
- **Region:** point of sale, delivery destination, branch, or customer residence. These definitions are not interchangeable; pick one agreed definition per metric.

Segmentation answers: **where are errors concentrated, who is affected, which rule is involved, since when did it occur, and which team owns the fix?** It is one layer of **evaluation context**, not a replacement for completeness, validity, accuracy, consistency, uniqueness, and timeliness checks.

### Lesson Objectives

Learners will be able to identify observation units and grouping keys; build transparent metrics with denominators; write SQL and Java to aggregate quality by source, product, and region; recognize issues like small-sample groups, unmapped region codes, and cross-segment duplicates; and establish alerts/quality gates traceable back to the pipeline.

## 2. Defining Context, Observation Unit, and Grouping Keys

Before computing rates, determine **grain**: is each row an order, an order line, an event, or an entity version? The running example in this lesson is **one order line item in a batch snapshot**. Table `stg_order_lines` has illustrative columns:

| Field | Role | Evaluation Notes |
|---|---|---|
| `batch_id` | Ingestion batch ID | Used to compare matching data scopes. |
| `source_system` | Source: `WEB`, `POS`, `PARTNER` | Source codes must be standardized and have owners. |
| `line_id` | Order-line key within a source | Snapshot business key: `(batch_id, source_system, line_id)`. |
| `product_code` | SKU code | Can map to `product_family` per catalog at occurrence time. |
| `product_family` | Product group: `ELECTRONICS`, `FOOD`, ... | Grouping key for comparison; also preserve unmapped codes. |
| `region_code` | Standardized delivery region | Must distinguish from warehouse or store region. |
| `quantity`, `unit_price` | Quantity and unit price | Used for domain and formula checks. |
| `reported_line_amount` | Source-reported line total | Used for consistency checks per agreed formula. |
| `currency` | Currency code | Currency and rounding conventions must be consistent. |
| `source_updated_at`, `ingested_at` | Source update and pipeline ingestion times | Used to measure ingestion latency. |

**Data assumption:** the table stores one snapshot per `batch_id`, and within a snapshot each `(source_system, line_id)` key must appear exactly once. If in reality CDC data contains multiple valid updates, check on the current version or add `event_version` to the key. Never apply snapshot uniqueness rules to a multi-version event stream.

### Choosing Meaningful Groupings

| Dimension | Investigation Question | Common Pitfall |
|---|---|---|
| Source | Which partner API frequently omits item codes? | Collapsing all partners into one `PARTNER` code, losing which provider failed. |
| Product | Which product line frequently miscalculates amounts or lacks units? | Using the *current* product catalog to relabel history, making last month's metrics shift inexplicably. |
| Region | Which delivery region has incomplete address data? | Mixing delivery region and store region, or comparing regions across timezones without normalization. |
| Intersection | What is happening in `WEB × ELECTRONICS × SOUTH`? | Over-splitting into tiny groups with only a few rows, producing noisy rates. |

For **data products**, replace `product_code/product_family` with `data_product_id` or `dataset_id`; e.g., comparing quality across `customer_360` and `sales_mart` by source and region. Never mix SKU codes and data-product IDs in the same grouping column without a clear hierarchy model.

### Normalizing Grouping Keys Before Evaluation

Some sources may send `HCM`, `Ho Chi Minh`, and `TP.HCM` for the same area. Teams need a **time-effective mapping table**, Unicode/casing normalization rules, and raw values preserved for traceability. Regions need clear hierarchies, e.g., `country → province → sales_region`; sales region names may shift with org changes.

Crucially, never drop rows missing `region_code` or `product_family` before aggregating: that makes **completeness look artificially good**. Route them into explicit buckets like `UNKNOWN_REGION`, `UNKNOWN_PRODUCT`, while also measuring mapping success rate. Blank sources should likewise go into `UNKNOWN_SOURCE` and be flagged as errors.

## 3. Defining the Six Quality Dimensions Within Each Segment

Metrics must declare **rule, numerator, denominator, unit, scope, and evaluation time**. For segment `g` with `N_g` eligible rows:

\[
\mathrm{PassRate}_{g,r} = 100 \times \frac{\#\{\text{rows in }g\text{ passing rule }r\}}{N_g}
\]

Rules can have **distinct populations**. For example, accuracy checks reconciling against vouchers apply only to rows with reliable vouchers; accuracy's denominator is **audited rows**, not all rows.

| Quality Dimension | Illustrative Segmented Rule | Key Nuances |
|---|---|---|
| **Completeness** | Required `source_system`, `line_id`, `product_code`, `region_code` present. | `UNKNOWN_*` buckets must appear in output; never "pre-clean" before measuring. |
| **Validity** | `quantity > 0`, `unit_price >= 0`, currency code in supported catalog. | Domain rules may vary by category; document exceptions explicitly. |
| **Accuracy** | Monetary value matches verified source voucher. | Cannot be proven solely by valid schema or internal formula checks. |
| **Consistency** | `reported_line_amount` matches `quantity × unit_price` per business contract. | Real formulas may involve tax, discounts, fees, and multiple currencies. |
| **Uniqueness** | No duplicate `(batch_id, source_system, line_id)` key. | Duplication must be computed over the **entire relevant set before splitting segments**. |
| **Timeliness** | `ingested_at − source_updated_at ≤ 30 minutes` and no missing/inverted timestamps. | Also measure freshness of published datasets, since timely ingest does not guarantee an up-to-date dashboard. |

Never collapse the six dimensions into a single "quality score" without documented weights, aggregation rules, and business criticality. A segment with 100% validity yet 0% timeliness can still be unusable for real-time operations.

## 4. Designing Multi-Level Segmented Reports

Start from overall dataset metrics to establish scale, then drill down:

`Overall → by source → by product → by region → by (source, product, region)`

These are **parallel views**; you cannot sum source-grouped rows directly with product-grouped rows because both recount the same underlying records.

```mermaid
flowchart TD
    A["Dataset / Batch"] --> B["Overall Metrics"]
    A --> C["By Source"]
    A --> D["By Product Family"]
    A --> E["By Region"]
    C --> F["Intersection: Source × Product × Region"]
    D --> F
    E --> F
    F --> G["Drill Down: Failing Rows, rule_id, batch_id"]
    G --> H["Source / Product / Region Owner"]
```

Illustrative example for **on-time arrival rate** (rates computed per segment):

| Source | Rows | On Time | Rate |
|---|---:|---:|---:|
| `WEB` | 10,000 | 9,000 | 90.00% |
| `POS` | 4,000 | 3,980 | 99.50% |
| `PARTNER` | 200 | 200 | 100.00% |
| **Overall** | **14,200** | **13,180** | **92.82%** |

The overall rate comes from total numerator / total denominator: `13,180 / 14,200 ≈ 92.82%`. **Never** take the simple unweighted average of 90%, 99.5%, and 100%, because the three sources differ vastly in volume. An unweighted average (96.5%) answers a different question—"average of source rates"—rather than "share of passing rows."

Beyond row counts, charts or dashboards should display **impact scale**: failing record counts, affected orders/customers, latency, segment criticality, and trend vs. comparable periods. If a source has only 5 rows, an 80% rate reflects a single error, so show `n=5` and confidence caveats before ranking segments.

## 5. SQL: Checking and Aggregating Across Three Dimensions

Examples use **PostgreSQL** on `stg_order_lines` per Section 2's grain and schema. `:batch_id` is a job parameter; time limits and currency lists are illustrative assumptions. The query computes row-level pass/fail flags and aggregates across the three dimensions. Flag `0` explicitly captures `NULL` values, avoiding missed errors due to SQL three-valued logic.

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_lines
    WHERE batch_id = :batch_id
),
keyed AS (
    SELECT s.*,
           COUNT(*) OVER (
               PARTITION BY batch_id, source_system, line_id
           ) AS key_occurrences
    FROM scoped AS s
),
checks AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        COALESCE(NULLIF(BTRIM(product_family), ''), 'UNKNOWN_PRODUCT')
            AS product_group,
        COALESCE(NULLIF(BTRIM(region_code), ''), 'UNKNOWN_REGION')
            AS region_group,
        CASE
            WHEN NULLIF(BTRIM(source_system), '') IS NOT NULL
             AND NULLIF(BTRIM(line_id), '') IS NOT NULL
             AND NULLIF(BTRIM(product_code), '') IS NOT NULL
             AND NULLIF(BTRIM(product_family), '') IS NOT NULL
             AND NULLIF(BTRIM(region_code), '') IS NOT NULL
            THEN 1 ELSE 0
        END AS completeness_ok,
        CASE
            WHEN quantity > 0 AND unit_price >= 0
             AND currency IN ('VND', 'USD')
            THEN 1 ELSE 0
        END AS validity_ok,
        CASE
            WHEN reported_line_amount IS NOT NULL
             AND quantity > 0 AND unit_price >= 0
             AND ABS(reported_line_amount - quantity * unit_price) <= 0.01
            THEN 1 ELSE 0
        END AS consistency_ok,
        CASE
            WHEN NULLIF(BTRIM(source_system), '') IS NOT NULL
             AND NULLIF(BTRIM(line_id), '') IS NOT NULL
             AND key_occurrences = 1
            THEN 1 ELSE 0
        END AS uniqueness_ok,
        CASE
            WHEN source_updated_at IS NOT NULL
             AND ingested_at IS NOT NULL
             AND ingested_at >= source_updated_at
             AND ingested_at - source_updated_at
                 <= INTERVAL '30 minutes'
            THEN 1 ELSE 0
        END AS timeliness_ok
    FROM keyed
)
SELECT
    source_group, product_group, region_group,
    COUNT(*) AS rows_checked,
    SUM(1 - completeness_ok) AS incomplete_rows,
    SUM(1 - uniqueness_ok) AS non_unique_key_rows,
    ROUND(100.0 * AVG(completeness_ok), 2)
        AS completeness_pct,
    ROUND(100.0 * AVG(validity_ok), 2)
        AS validity_pct,
    ROUND(100.0 * AVG(consistency_ok), 2)
        AS consistency_pct,
    ROUND(100.0 * AVG(uniqueness_ok), 2)
        AS uniqueness_pct,
    ROUND(100.0 * AVG(timeliness_ok), 2)
        AS timeliness_pct
FROM checks
GROUP BY source_group, product_group, region_group
ORDER BY timeliness_pct ASC, rows_checked DESC;
```

**Reading results properly:**

1. The query only produces groups with at least one row. **An empty batch emits zero rows**; check total received counts separately against manifests/schedules. An expected segment with zero rows must also be detected by comparing against an expected-segments list.
2. Uniqueness rate is the **share of rows with a unique key in the snapshot**, not the share of distinct keys. Both rows sharing a duplicate key are marked failing.
3. Duplicate flags are computed **before grouping**. If two rows share a key yet have different `product_family` or `region_code`, both are still caught. Computing `COUNT(*)` per key inside each segment easily hides this error.
4. `consistency_pct` checks an internal formula only; **never rename it to accuracy**. The formula omits discounts, taxes/fees, and a 0.01 tolerance does not suit all currencies. Formulas and rounding rules must align with business contracts.
5. Inspect `UNKNOWN_*` buckets, `NULL` fields, and segment distributions. If source/product/region mappings are unstandardized, segments will still be split incorrectly.

### Accuracy Metrics Need a Separate Reconciled Set

Suppose `verified_lines` contains exactly **one verified voucher** per `(batch_id, source_system, line_id)` with `verified_amount` and `is_approved`; ensure reference-table uniqueness before joining. Cases where two source rows share a key are uniqueness errors, excluded from one-to-one reconciliation and investigated separately.

```sql
WITH source_keys AS (
    SELECT
        batch_id, source_system, line_id,
        COUNT(*) AS source_rows,
        MAX(product_family) AS product_family,
        MAX(region_code) AS region_code,
        MAX(reported_line_amount) AS reported_line_amount
    FROM stg_order_lines
    WHERE batch_id = :batch_id
      AND NULLIF(BTRIM(source_system), '') IS NOT NULL
      AND NULLIF(BTRIM(line_id), '') IS NOT NULL
    GROUP BY batch_id, source_system, line_id
),
audited AS (
    SELECT s.source_system,
           COALESCE(NULLIF(BTRIM(s.product_family), ''),
                    'UNKNOWN_PRODUCT') AS product_group,
           COALESCE(NULLIF(BTRIM(s.region_code), ''),
                    'UNKNOWN_REGION') AS region_group,
           CASE
               WHEN ABS(s.reported_line_amount - v.verified_amount)
                    <= 0.01
               THEN 1 ELSE 0
           END AS accurate
    FROM source_keys AS s
    JOIN verified_lines AS v
      ON v.batch_id = s.batch_id
     AND v.source_system = s.source_system
     AND v.line_id = s.line_id
    WHERE s.source_rows = 1
      AND v.is_approved = TRUE
      AND s.reported_line_amount IS NOT NULL
      AND v.verified_amount IS NOT NULL
)
SELECT source_system, product_group, region_group,
       COUNT(*) AS audited_rows,
       SUM(accurate) AS accurate_rows,
       ROUND(100.0 * AVG(accurate), 2) AS accuracy_pct
FROM audited
GROUP BY source_system, product_group, region_group;
```

**Accuracy must only be reported for the audited subset.** Alongside `accuracy_pct`, publish `audited_rows` and **audit coverage** (audited rows / expected rows in scope). Checking only easy-to-verify rows biases the sample and misrepresents the segment. Vouchers must also share the same amount definition, currency, and effective timestamp.

### Aggregating Multiple Levels Without Double-Counting

For dashboards, persist row-level pass flags from the `checks` CTE into an intermediate metrics table with `batch_id`, `rule_version`, and standardized grouping dimensions, then run `GROUPING SETS`:

```sql
-- group_quality_flags holds one row per source row in snapshot
-- with source_group, product_group, region_group, timeliness_ok.
SELECT
    CASE WHEN GROUPING(source_group) = 1
         THEN 'ALL_SOURCES' ELSE source_group END AS source_group,
    CASE WHEN GROUPING(product_group) = 1
         THEN 'ALL_PRODUCTS' ELSE product_group END AS product_group,
    CASE WHEN GROUPING(region_group) = 1
         THEN 'ALL_REGIONS' ELSE region_group END AS region_group,
    COUNT(*) AS rows_checked,
    ROUND(100.0 * AVG(timeliness_ok), 2) AS timeliness_pct
FROM group_quality_flags
WHERE batch_id = :batch_id
GROUP BY GROUPING SETS (
    (),
    (source_group),
    (product_group),
    (region_group),
    (source_group, product_group, region_group)
);
```

`ALL_*` denotes an aggregation level, whereas `UNKNOWN_*` denotes truly missing values. **Never conflate the two.** If storing multiple aggregation levels in one table, include an `aggregation_level` column or `GROUPING` flags so dashboards do not accidentally sum pre-aggregated rows.

## 6. Java: Grouping Check Outcomes and Preserving Denominators

In a Java pipeline, first evaluate rules per record while checking uniqueness across the **whole batch** or via appropriate storage constraints. Next, aggregate across the three dimensions. This Java 17 example takes a list of `Observation` records with precomputed flags and computes segmented rates; `accurate` is `null` when a row lacks reconciliation evidence.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class GroupQualityMetrics {
    record Flags(
        boolean complete,
        boolean valid,
        Boolean accurate,    // null = not yet reconciled
        boolean consistent,
        boolean unique,
        boolean timely
    ) {}

    record Observation(
        String source, String productFamily, String region,
        Flags flags
    ) {}

    record GroupKey(String source, String product, String region) {}

    static String groupValue(String value, String unknown) {
        return value == null || value.isBlank()
            ? unknown : value.trim();
    }

    static double percent(long passed, long eligible) {
        // NaN = insufficient denominator to publish a rate
        return eligible == 0 ? Double.NaN : 100.0 * passed / eligible;
    }

    static void report(List<Observation> observations) {
        Map<GroupKey, List<Observation>> groups =
            observations.stream().collect(Collectors.groupingBy(
                o -> new GroupKey(
                    groupValue(o.source(), "UNKNOWN_SOURCE"),
                    groupValue(o.productFamily(), "UNKNOWN_PRODUCT"),
                    groupValue(o.region(), "UNKNOWN_REGION")
                )
            ));

        groups.forEach((key, rows) -> {
            long total = rows.size();
            long complete = rows.stream()
                .filter(o -> o.flags().complete()).count();
            long timely = rows.stream()
                .filter(o -> o.flags().timely()).count();
            long audited = rows.stream()
                .filter(o -> o.flags().accurate() != null).count();
            long accurate = rows.stream()
                .filter(o -> Boolean.TRUE.equals(o.flags().accurate()))
                .count();

            System.out.printf(
                "%s | n=%d | completeness=%.2f%%"
                  + " | timeliness=%.2f%% | accuracy=%.2f%% (audited=%d)%n",
                key, total,
                percent(complete, total),
                percent(timely, total),
                percent(accurate, audited), audited
            );
        });
    }
}
```

In production, persist **pass counts and eligible counts**, not just rounded percentages. That preserves weighted aggregation across groups. `NaN` here denotes *unmeasured*; when persisting to a database or API, convert to `NULL` / "N/A" per data contract rather than treating it as 100% pass.

**Scaling note:** this example collects everything in memory for clarity. For large pipelines, SQL aggregation, keyed windowed stream aggregation, or distributed processing engines are more appropriate. On reprocessing, ensure batch idempotency so record counts are not doubled.

## 7. Context-Preserving Anomaly Monitoring by Segment

A global threshold like `timeliness >= 95%` is a starting point, not enough on its own. Segmentation reveals:

1. **Source incidents:** a partner upgrades an API version, spiking missing `product_code` solely in `PARTNER`.
2. **Product incidents:** weighed goods switch units from grams to kilograms, breaking `quantity` and `reported_line_amount` across multiple rows.
3. **Region incidents:** address-mapping service lacks new province codes, creating a spike in `UNKNOWN_REGION`.
4. **Intersection incidents:** errors happen only in `WEB × ELECTRONICS × SOUTH`, while `WEB` or `SOUTH` individually look nearly normal.

Compare across matching **seasonality, day of week, time of day, and pipeline version**; e.g., Monday afternoon vs. last Monday afternoon, not blindly vs. Sunday night. If a region's sales suddenly surge, absolute errors can rise even when the *error rate* holds steady. Monitor simultaneously:

- `rows_checked`, `failed_rows`, `pass_rate`, and count of expected segments producing zero data.
- Deviations against **that segment's own** baseline; small-volume segments need minimum thresholds or proper confidence intervals.
- Shares of `UNKNOWN_SOURCE`, `UNKNOWN_PRODUCT`, `UNKNOWN_REGION`, and catalog mapping success rate.
- Ingestion latency and freshness of **published** data; a source may deliver on time while a regional aggregation job stalls.
- Violations by `rule_id` and `rule_version` to separate data bugs from rule-change effects.

Example showing two different alert situations:

| Observation | Initial Conclusion | Action |
|---|---|---|
| `WEB × FOOD × NORTH`: 5 rows, 1 failing → 80% pass | Segment too small to infer a trend. | Keep alert if error is critical; display `n=5` and inspect comparable periods. |
| `WEB × FOOD × NORTH`: 5,000 rows, 1,000 failing → 80% pass | Clear large-scale issue. | Prioritize investigating source/transform; inspect affected batch. |
| `PARTNER`: zero rows in expected period | Entire segment missing; never score 100% pass. | Check file delivery schedule, manifest, connection health, and owner. |

When segmentation creates too many combinations, apply minimum volume cutoffs for charts, prioritize critical segments, and drill down on demand. **Never hide severe errors** just because a segment has few rows; only mark statistical rate metrics as "insufficient sample."

## 8. Quality Gates and Impact-Based Bad-Record Handling

Segmented results should drive operational decisions: **publish, publish with warning, quarantine records, or block the affected data slice**. Example policy agreed with the data owner:

| Condition | Illustrative Decision |
|---|---|
| Missing `line_id`, duplicate business key, or negative amount | Quarantine failing rows; may block dependent summaries until reconciled. |
| Unmapped region code | Route to `UNKNOWN_REGION` and mapping review queue; if regional reporting is primary, block affected slice. |
| Critical segment has `timeliness < 95%` with sufficient sample | Alert source owner directly, citing batch, segment, and impact scale. |
| Expected region missing from batch | Raise missing-data / SLA alert; never mark "zero errors." |
| Small-volume segment violates a high-risk rule | Alert on concrete event/error, not percentage alone. |

Each incident should capture `dataset_id`, `batch_id`, `source_group`, `product_group`, `region_group`, `rule_id`, `rule_version`, `rows_checked`, `failed_rows`, severity, and `owner`. For failing records, retain a pointer to raw payload and evaluation timestamp; protect personal data via access controls. On replay, idempotency keys must prevent events/order lines from being counted twice.

**Responsibility boundaries:** source system owners fix originating data, product/region catalog owners maintain mappings, data engineering runs rules and pipelines, and the data product owner decides publication eligibility. One bug may involve multiple teams, yet must have one primary accountable contact.

## 9. Practice Exercise: Tracing Low-Quality Segments

Suppose an analytics team prepares a daily revenue dashboard using `WEB` and `POS` data across two product families (`FOOD`, `ELECTRONICS`) and two regions (`NORTH`, `SOUTH`). The dataset has 20,000 input rows in batch `B-1209`. Rules include:

- **DQ-COMP:** complete line key, SKU code, product family, and region code.
- **DQ-VAL:** `quantity > 0`, `unit_price >= 0`, valid currency code.
- **DQ-UNIQ:** non-duplicate line key in snapshot regardless of assigned group.
- **DQ-CONS:** reported amount matches contract formula.
- **DQ-TIME:** source changes reach staging within 30 minutes.
- **DQ-ACC:** reconciled against trusted vouchers, only for audit-eligible rows.

Summarized numbers for rule `DQ-TIME`:

| Source | Product Family | Region | Rows | On Time |
|---|---|---|---:|---:|
| `WEB` | `FOOD` | `NORTH` | 4,000 | 3,960 |
| `WEB` | `FOOD` | `SOUTH` | 3,000 | 2,970 |
| `WEB` | `ELECTRONICS` | `NORTH` | 3,000 | 2,940 |
| `WEB` | `ELECTRONICS` | `SOUTH` | 2,000 | 1,400 |
| `POS` | `FOOD` | `NORTH` | 3,000 | 2,985 |
| `POS` | `FOOD` | `SOUTH` | 2,000 | 1,990 |
| `POS` | `ELECTRONICS` | `NORTH` | 2,000 | 1,980 |
| `POS` | `ELECTRONICS` | `SOUTH` | 1,000 | 990 |
| **Total** | | | **20,000** | **19,215** |

Tasks:

1. Compute overall `timeliness_pct` and per-source `timeliness_pct`. Identify the intersection segment causing most failures.
2. Write SQL returning `source_group`, `product_group`, `region_group`, `rows_checked`, `failed_rows`, `timeliness_pct`, ordered by **failed_rows descending**.
3. Suppose `WEB × ELECTRONICS × SOUTH` has 80 duplicate-key rows where each duplicate pair belongs to different `region_code` values in the two source rows. Explain why uniqueness must be evaluated before segmenting.
4. Suppose a new region code is absent from the mapping table. Design the `UNKNOWN_REGION` bucket, mapping coverage metric, and remediation owner.
5. Write Java grouping quality flags across all three dimensions. Show how accuracy returns "N/A" when zero rows are audited.
6. Propose alert conditions for critical segments and a mechanism distinguishing **completely missing segments** from **present segments with high error counts**.

**Self-Check Results:** overall has `19,215/20,000 = 96.075%` on time (rounded to two decimals: **96.08%**). Segment `WEB × ELECTRONICS × SOUTH` has `1,400/2,000 = 70%`, accounting for **600/785** late rows across the dataset, or roughly **76.43% of all late rows**. Source `WEB` has `11,270/12,000 ≈ 93.92%` and `POS` has `7,945/8,000 ≈ 99.31%`. Thus investigating the intersection segment is far more effective than looking only at overall percentages.

## 10. Checklist Before Publishing a Segmented Scorecard

1. **Definitions:** confirmed grain, business keys, sources, and snapshot timing; explicitly defined what "product" and "region" mean.
2. **Scope:** maintain expected-segments list, separate missing-data segments from high-quality segments; preserve `UNKNOWN_*` in stats.
3. **Rules:** measure six dimensions per purpose; accuracy has comparison sources, uniqueness uses proper scope, timeliness has explicit SLAs.
4. **Denominators:** display row counts, passed, failed, and eligible counts; never average segment rates as overall rate.
5. **Comparability:** standardize catalogs, mapping versions, and time; control for small samples, seasonality, and schema shifts.
6. **Actionability:** reports trace to specific batch/rule/owner, backed by quality gates, quarantine, idempotent replay, and source feedback loops.

Completing these steps moves operations from the vague question "is this data good?" to an actionable question: **"Which source, product group, and region is violating which rule, how many rows are affected, and who will fix it?"** That is the value of segmented evaluation in data quality governance across collection, processing, and consumption.

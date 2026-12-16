# Discovering Candidate Keys and Inter-Column Dependencies

> **Chapter:** Data Profiling  
> **Module:** DATA_QUALITY  
> **Objective:** Use **data profiling** to propose and verify candidate keys, functional dependencies, and inter-column relationships; turn findings into operational quality rules in SQL and Java.

## 1. Why Profile Keys and Dependencies?

When receiving a new data table, developers often know column types without knowing **what a single row represents**. A column named `id` is not guaranteed to be unique, and a two-column combination thought to be a key can repeat when systems resend data or when a `JOIN` multiplies rows.

Three early questions to answer:

1. **Which column or combination of columns uniquely identifies a record?** This is candidate-key profiling.
2. **Given values of certain columns, is another column's value necessarily uniquely determined?** This is functional dependency profiling.
3. **Are observed relationships true business rules, or merely accidental in the current sample?** This is semantic and scope validation.

In DATA_QUALITY, these findings support the six quality dimensions:

| Quality dimension | Role of profiling |
| --- | --- |
| **Uniqueness** | Discover single/composite keys and detect duplicate key values. |
| **Completeness** | Identify required key components and missing or invalid values. |
| **Consistency** | Check whether the same determinant maps to conflicting dependent values. |
| **Validity** | Check formats, value domains, key ranges, and referential rules. |
| **Accuracy** | Use confirmed relationships to flag suspects, while requiring authoritative sources to prove right/wrong values. |
| **Timeliness** | Account for record timestamps and versions when checking keys, relationships, and batch-by-batch drift. |

Key takeaway: **statistical discovery does not automatically become a business constraint**. A sample with no counterexamples only shows the relationship **has not yet been refuted within the observed scope**.

## 2. Running Dataset: Order Line Items

Assume staging table `stg_order_lines` stores **each current line item of an order**, with columns:

| Column | Expected meaning |
| --- | --- |
| `order_id` | Order ID from the source sales system. |
| `line_no` | Line item sequence number **within an order**. |
| `customer_id` | Customer ID of the order, potentially missing under an approved policy. |
| `currency_code` | Currency applied to the order. |
| `product_id` | Product ID of the line item. |
| `quantity` | Quantity on the line item. |
| `unit_price_minor` | Unit price in the smallest currency unit of `currency_code`. |
| `updated_at` | Timestamp when the record was updated in the source system. |
| `ingested_at` | Timestamp when the pipeline received the record. |

Assumed lesson context: the post-normalization table is a **snapshot** (each current line item appears once), an order can have multiple line items, and each order belongs to one customer and one currency within the same source version scope.

Hypothetical profiling sample:

| Row | `order_id` | `line_no` | `customer_id` | `currency_code` | `product_id` |
| ---: | --- | ---: | --- | --- | --- |
| 1 | O100 | 1 | C01 | VND | P10 |
| 2 | O100 | 2 | C01 | VND | P11 |
| 3 | O101 | 1 | C02 | VND | P12 |
| 4 | O101 | 1 | C02 | VND | P12 |
| 5 | O102 | 1 | C03 | USD | P13 |
| 6 | O102 | 2 | C99 | USD | P14 |
| 7 | O103 | 1 | `NULL` | VND | P15 |

Here, rows 3–4 duplicate `(order_id, line_no)`, and O102 has two different `customer_id`s. These are **signals** violating two hypotheses:

- `(order_id, line_no)` may be the **intended candidate key**, yet the current sample **fails** due to duplicate O101–1.
- `order_id → customer_id` may be a **business functional dependency**, yet O102 is a **counterexample** if the table truly has the agreed grain and scope.

Meanwhile O103 has `customer_id = NULL`: check walk-in/unidentified customer policies before concluding a completeness error. Never lump empty rows into functional dependency violations.

## 3. What Is a Candidate Key?

Let `R` be the set of rows in a relation and `K` be a set of one or more columns. Theoretically, `K` is a **candidate key** when:

1. **Unique:** No two distinct rows in the relation share the same tuple of values `K`.
2. **Minimal:** Removing any column from `K` destroys uniqueness.

In real data systems, you must also define **required key components** and how empty values are normalized. A column containing `NULL` should not be treated as a reliable record key in a pipeline unless a specialized identification policy is explicitly designed.

### 3.1. Distinguishing Related Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **Candidate key** | Minimal column set capable of identifying a row per the business model. | `(order_id, line_no)` of a line item after deduplication. |
| **Primary key** | One candidate key chosen as the primary key in relational design. | Choosing `(order_id, line_no)` to declare `PRIMARY KEY`. |
| **Alternate key** | Other candidate keys not chosen as the primary key. | `line_item_uuid` if uniquely and stably issued by the source. |
| **Superkey** | Column set sufficient to identify a row, possibly containing redundant columns. | `(order_id, line_no, product_id)` when the first pair is already a key. |
| **Surrogate key** | Added identifier, usually carrying no business meaning. | `row_sk` generated upon loading into a data warehouse. |
| **Business/natural key** | Identifier or composite defined by business semantics. | `(source_system, order_id, line_no)` when multiple sources share order IDs. |

A surrogate key `row_sk` does not prevent a table from holding the same business line item twice: two copies assigned distinct `row_sk`s can still **duplicate the business key**.

### 3.2. Keys Depend on Grain and Scope

Before evaluating uniqueness, establish:

- **Grain:** one current line item, one change event, one CDC record, or one daily line snapshot?
- **Scope:** are order IDs unique enterprise-wide or only within `source_system`, `tenant_id`, or `store_id`?
- **Time:** is the data a snapshot or multi-version history? In SCD2 history, the same business key can appear across multiple effective intervals.
- **Empty conventions:** do `NULL`, empty strings, whitespace-only strings, and `UNKNOWN` mean the same thing?
- **Normalization conventions:** do case, spaces, Unicode forms, prefixes, and number formatting distinguish keys?

For example, in an event table `order_line_events`, `(order_id, line_no)` is **not unique** because each update produces a new event. You may need `event_id` or `(order_id, line_no, event_version)`; however, the correctness of `event_version` must also be verified.

## 4. Profiling Keys with SQL

The following queries illustrate **PostgreSQL**. Assume data is loaded into `stg_order_lines`, with `order_id` as text and `line_no` as integer. In production pipelines, substitute actual table names, columns, normalization, and scope filters per the source contract.

### 4.1. Quick Profiling: Scale, Blanks, and Distinctness

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE line_no IS NULL OR line_no <= 0
    ) AS invalid_line_no_rows,
    COUNT(DISTINCT order_id) AS distinct_non_null_order_ids,
    COUNT(DISTINCT line_no) AS distinct_non_null_line_nos
FROM stg_order_lines;
```

`COUNT(DISTINCT c)` in PostgreSQL **skips `NULL`**, so `NULL` counts must be reported separately. The ratio `COUNT(DISTINCT c) / COUNT(*)` only **ranks candidate columns for inspection**; it does not prove a valid key—a near-unique column may still have duplicates or missing values.

For instance, `order_id` repeats across multiple line items so it cannot be this table's single-column key, while `line_no` just numbers 1, 2, 3 within each order and cannot stand alone either.

### 4.2. Finding Duplicates on a Single Column

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

This query returns `order_id`s appearing multiple times—**do not assume that is an error**. In a line-item table, one order having multiple products is normal; this is evidence that **`order_id` cannot be the single-column key of line items**.

### 4.3. Checking Composite Key `(order_id, line_no)`

```sql
SELECT order_id, line_no, COUNT(*) AS occurrences
FROM stg_order_lines
WHERE order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
  AND line_no IS NOT NULL
GROUP BY order_id, line_no
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id, line_no;
```

If rows are returned, the composite-key hypothesis **is refuted on the current dataset**. If no rows are returned, you must still separately check rows **missing key components**, verify uniqueness across the **entire required scope**, and confirm semantics with the business owner.

Summary query for a batch/snapshot:

```sql
WITH missing AS (
    SELECT COUNT(*) AS missing_key_rows
    FROM stg_order_lines
    WHERE order_id IS NULL
       OR BTRIM(order_id) = ''
       OR line_no IS NULL
       OR line_no <= 0
),
valid_key_groups AS (
    SELECT order_id, line_no, COUNT(*) AS occurrences
    FROM stg_order_lines
    WHERE order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
      AND line_no IS NOT NULL
      AND line_no > 0
    GROUP BY order_id, line_no
),
duplicate_summary AS (
    SELECT
        COALESCE(
            SUM(occurrences - 1) FILTER (WHERE occurrences > 1),
            0
        ) AS duplicate_extra_rows,
        COUNT(*) FILTER (WHERE occurrences > 1)
            AS duplicate_key_groups
    FROM valid_key_groups
)
SELECT
    (SELECT COUNT(*) FROM stg_order_lines) AS total_rows,
    missing.missing_key_rows,
    duplicate_summary.duplicate_key_groups,
    duplicate_summary.duplicate_extra_rows
FROM missing CROSS JOIN duplicate_summary;
```

Here `duplicate_extra_rows` is the **excess row count** relative to keeping one row per valid key: a 3-row duplicate group contributes 2 excess rows. `duplicate_key_groups` is the **count of duplicated key values**, distinct from excess rows. These are different numerators/denominators and must be stated before computing error rates.

### 4.4. Verifying Key Minimality

For `(order_id, line_no)`, demonstrate on the profiled data that:

- `order_id` **alone is not unique** (one order has multiple lines).
- `line_no` **alone is not unique** (many orders have line 1).
- `(order_id, line_no)` **is unique and complete** once erroneous data is resolved.

If a single column is already unique, adding another column yields a **superkey**, no longer minimal. With three or more columns, check proper subsets; observing duplicates upon dropping a column proves minimality **on current data**, not as a substitute for business specifications.

Never claim `(order_id, line_no)` is an actual enforced key **in the 7-row sample** because O101–1 is duplicated. The accurate output at this stage is: **intended candidate key by business design, with real violations requiring investigation**.

### 4.5. Conditional and Versioned Keys

Sometimes uniqueness applies only to a subset—for example, each product has only one active price per store:

```sql
SELECT store_id, product_id, COUNT(*) AS active_versions
FROM product_prices
WHERE is_current IS TRUE
GROUP BY store_id, product_id
HAVING COUNT(*) > 1;
```

This checks **conditional uniqueness** where `is_current = true`; it does not mean `(store_id, product_id)` is a key across **the entire price history**. Depending on platform and definition, enforce via partial unique indexes or non-overlapping effective ranges. In production, also check nullable columns and multi-tenant/multi-source rules.

## 5. Functional Dependencies Between Columns

### 5.1. Definition and Interpretation

Given column sets `X` and `Y` in the same relation, the notation:

\[
X \rightarrow Y
\]

is read **"X functionally determines Y"**: for **every pair of rows** sharing the same X value, they must share the same Y value. In relational theory, this applies to relation values; in real data containing `NULL`s, state the comparison policy explicitly or separate unknown cases from confirmed contradictions.

Hypotheses in the order-line table:

- `(order_id, line_no) → product_id, quantity, unit_price_minor`: when this pair identifies a unique row, it logically determines all other columns in the same snapshot.
- `order_id → customer_id`: if under the business model each order belongs to one customer in the active version.
- `order_id → currency_code`: if each order uses a single currency.
- **Do not infer** `product_id → unit_price_minor`: the same product can have different prices over time, markets, customers, or promotions.

A dependency `X → Y` **does not imply** `Y → X`. Many orders share a `customer_id`, so `customer_id` does not uniquely determine `order_id`.

### 5.2. Cases That Are Not Functional Dependencies

| Observed phenomenon | Why it is insufficient |
| --- | --- |
| Two numeric columns are highly correlated | Correlation measures statistical association, not **one unique Y per X**. |
| 95% of orders share `currency_code` by country | A country can transact in multiple currencies; high prevalence does not establish a strict rule. |
| `product_id` matches one product name this month | Names can change or vary by version/language; confirm time scope and locale. |
| Column X is unique in a 100-row sample | When every X appears once, `X → Y` holds **vacuously on the sample** for every Y; proves almost nothing semantically. |
| History table has `order_id` and multiple `status`es | May reflect an event model; checking current status requires specifying version/as-of time. |

**Major risk of automated discovery:** Algorithms can emit thousands of spurious dependencies caused by surrogate keys, near-unique columns, small samples, or lack of diversity. Rank findings by support, confidence, scope, and business plausibility.

## 6. Detecting Functional Dependency Violations with SQL

Hypothesis to test: `order_id → customer_id` in the grain-locked snapshot. If the same order has two **different known customer IDs**, there is evidence of a contradiction.

### 6.1. Counting Distinct Y Values per X

```sql
SELECT
    order_id,
    COUNT(*) AS rows_in_order,
    COUNT(DISTINCT customer_id) AS known_customer_variants,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) AS missing_customer_rows
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1
    OR COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) > 0
ORDER BY order_id;
```

The query produces **two kinds of evidence that must stay separate**:

- `known_customer_variants > 1`: at least two **distinct non-NULL** `customer_id` values exist—a counterexample to the functional dependency once values are normalized and the model is confirmed.
- `missing_customer_rows > 0`: missing values exist, requiring **completeness** and guest-checkout policy checks; missingness alone does not prove two different customers.

Note: `COUNT(DISTINCT customer_id)` counts empty strings as a distinct value if present; in practice, normalize blanks to `NULL` or count `NULLIF(BTRIM(customer_id), '')` per contract. The query below illustrates normalizing **during profiling** to prevent misinterpretation:

```sql
WITH normalized AS (
    SELECT
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM stg_order_lines
)
SELECT
    order_key,
    COUNT(DISTINCT customer_key) AS known_customer_variants,
    COUNT(*) FILTER (WHERE customer_key IS NULL) AS unknown_customer_rows
FROM normalized
WHERE order_key IS NOT NULL
GROUP BY order_key
HAVING COUNT(DISTINCT customer_key) > 1
ORDER BY order_key;
```

If `customer_id` is case-sensitive, `BTRIM` alone is insufficient—or `UPPER` must be applied only when ID semantics permit; otherwise normalization could falsely merge two distinct keys.

### 6.2. Checking Multiple Dependencies on One Key

```sql
SELECT
    order_id,
    COUNT(DISTINCT NULLIF(BTRIM(customer_id), ''))
        AS distinct_known_customers,
    COUNT(DISTINCT NULLIF(BTRIM(currency_code), ''))
        AS distinct_known_currencies
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(DISTINCT NULLIF(BTRIM(customer_id), '')) > 1
    OR COUNT(DISTINCT NULLIF(BTRIM(currency_code), '')) > 1;
```

If `currency_code` varies across lines of the same order, trace the cause: bad mapping, multi-currency orders, source-merge bug, or a wrong assumption that each order uses one currency. The query shows **which orders need investigation**; it cannot decide which source is right.

### 6.3. Estimating Violation Severity Across Known Values

To prioritize remediation, count **X groups with multiple Ys** and **rows outside the most common Y value**. The snippet below considers only non-empty customer IDs, counting each input row once:

```sql
WITH observed_pairs AS (
    SELECT
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM stg_order_lines
),
frequencies AS (
    SELECT order_key, customer_key, COUNT(*) AS rows_for_pair
    FROM observed_pairs
    WHERE order_key IS NOT NULL AND customer_key IS NOT NULL
    GROUP BY order_key, customer_key
),
per_order AS (
    SELECT
        order_key,
        SUM(rows_for_pair) AS known_rows,
        MAX(rows_for_pair) AS majority_rows,
        COUNT(*) AS customer_variants
    FROM frequencies
    GROUP BY order_key
)
SELECT
    COUNT(*) AS orders_with_known_customer,
    COUNT(*) FILTER (WHERE customer_variants > 1)
        AS conflicting_orders,
    COALESCE(SUM(known_rows - majority_rows), 0)
        AS minority_rows,
    ROUND(
        COALESCE(SUM(known_rows - majority_rows), 0)::numeric
        / NULLIF(COALESCE(SUM(known_rows), 0), 0),
        4
    ) AS minority_row_share
FROM per_order;
```

If an order has customer values `C01, C01, C99`, the "minority" row count is 1. **However, the most frequent value is not guaranteed to be right.** `minority_row_share` helps rank anomaly severity; it **never** authorizes overwriting `C99` with `C01` or calling it an "accuracy error rate" without an authoritative source.

If `orders_with_known_customer = 0`, the ratio returns `NULL`; handle empty/zero-denominator datasets explicitly. Also report **rows missing `customer_id`** separately since they were excluded from this dependency statistic.

### 6.4. Checking Conditional/Scoped Functional Dependencies

A dependency may hold only within a slice. For example, `product_id → product_name` is expected only within the same catalog `language_code` and `effective_date`. A better candidate relationship is:

```text
(product_id, language_code, effective_version) -> product_name
```

Do not discover a relationship on daily records and turn it into an unconditional eternal rule. `tenant_id`, market, source, order type, and version are **context dimensions** that often belong on the left-hand side of a dependency.

## 7. Other Dependencies Worth Profiling

### 7.1. Inclusion Dependencies and Foreign Keys

A common cross-table relationship:

```text
order_lines.order_id ⊆ orders.order_id
```

Every `order_id` in order lines must exist in orders within the same scope. This is an **inclusion dependency** related to referential/foreign-key integrity; it **differs** from an intra-table functional dependency `X → Y`.

```sql
SELECT
    l.order_id,
    COUNT(*) AS orphan_line_rows
FROM stg_order_lines AS l
WHERE l.order_id IS NOT NULL
  AND BTRIM(l.order_id) <> ''
  AND NOT EXISTS (
      SELECT 1
      FROM orders_snapshot AS o
      WHERE o.order_id = l.order_id
  )
GROUP BY l.order_id
ORDER BY orphan_line_rows DESC, l.order_id;
```

Before reporting "line items without parent order," account for **parent-table load lag**, tenant/source scope, soft deletes, and snapshot cutoff. If the parent order is delayed by pipeline lag, this may be an undecidable state during the grace period or a timeliness issue—do not assume the line item itself is factually wrong.

### 7.2. Cross-Column Conditional Constraints

For instance, "`PAID` orders must have `paid_at`" is an inter-column business rule:

```sql
SELECT order_id
FROM orders_snapshot
WHERE status = 'PAID'
  AND paid_at IS NULL;
```

This rule is a **logical condition / quality rule**, not a functional dependency just because it involves two columns. If the source has enrichment lag, evaluate alongside watermarks and contracts to decide whether a violation has occurred at check time.

### 7.3. Correlations and Arithmetic Relationships

Profiling correlation between `quantity` and `line_amount_minor`, or checking `line_amount_minor = quantity * unit_price_minor - discount_minor`, exposes calculation anomalies. These differ from functional dependencies in the sense of "same X always yields same Y." When reconciling monetary formulas, factor in taxes, rounding, currency units, and agreed discount policies.

## 8. Automated Key and Dependency Discovery Workflow

With dozens or hundreds of columns, testing every combination is expensive. For `n` columns there are `2^n - 1` non-empty subsets; testing all dependencies can be far larger. A controlled workflow should:

1. **Lock data scope.** Choose table, partition, tenant, snapshot, or history; record `dataset_version`, profiling timestamp, and row count.
2. **Profile single columns.** Check types, blank rates, distributions, cardinality, distinct counts, and top values; separate surrogate, measure, and identifier columns.
3. **Propose single-column keys.** Prioritize `id`, UUID, and business codes with high distinctness and low missingness; check **actual duplicates** rather than relying on near-100% distinctness.
4. **Selectively expand to composite keys.** Add columns only when meaningful for grain/source; stop expanding a set once unique when seeking **minimal keys**, since larger supersets are mere superkeys.
5. **Explore functional dependencies from meaningful keys.** Given `X`, group by `X`, measure distinct `Y` counts and how often `X` repeats enough to test the relation; handle `NULL` separately.
6. **Rank and verify with business.** Prioritize explainable dependencies with many repeated `X` groups, high coverage, cross-batch stability, and owner confirmation.
7. **Operationalize as rules and track over time.** Assign rule IDs, applicability context, scope, thresholds, versions, owners, and violation actions; monitor metrics after every load.

```mermaid
flowchart TD
    A["Lock grain, scope, timestamp"] --> B["Profile nulls / cardinality / distributions"]
    B --> C["Generate key and dependency hypotheses"]
    C --> D["Test counterexamples on full scope"]
    D --> E{"Violation evidence found?"}
    E -->|Yes| F["Record violating groups/rows and investigate"]
    E -->|Not yet| G["Verify semantics with owner"]
    F --> G
    G --> H{"Rule confirmed?"}
    H -->|Yes| I["Define tests, metrics, SLAs, and handling"]
    H -->|No / insufficient| J["Retain hypothesis, gather more evidence"]
    I --> K["Check per batch/partition and monitor drift"]
    K --> B
```

### 8.1. Using Sample Data Correctly

- Use stratified sampling across **source, time, customer, status, and partition** to avoid missing edge segments; track how many records were unsampled.
- Approximate cardinality or sketches can **prioritize** candidate key columns, but **confirming key constraints** requires exact checks on the required scope.
- "Zero violations" in a 10,000-row sample **cannot guarantee** zero violations in 100 million rows; a single duplicate in the unsampled portion is a counterexample.
- For functional dependencies, report how many LHS groups have **two or more rows**. If every `X` appears once, observing 0 violations has virtually zero semantic verification value.
- On daily spikes, check schema changes, source versions, ingestion methods, late arrivals, and grain shifts before concluding business rules changed.

### 8.2. Support Metrics for a Functional Dependency

A useful report for `order_id → customer_id` can include:

| Metric | Meaning |
| --- | --- |
| `evaluated_rows` | Rows in check scope. |
| `known_value_rows` | Rows with both valid `order_id` and non-empty `customer_id`. |
| `repeated_order_groups` | Count of `order_id`s with ≥2 rows having known customer values. |
| `conflicting_order_groups` | Count of `order_id` groups with >1 distinct customer value. |
| `missing_customer_rows` | Rows missing customer ID, evaluated separately per policy. |
| `minority_row_share` | Share of rows outside the most frequent Y value; discrepancy measure, not accuracy. |

No threshold like "confidence > 99%" turns an observed pattern into a strict functional dependency. A **strict functional dependency** is refuted by a single valid counterexample in scope; "approximate FDs" are a **separate analytical model** requiring explicit tolerances and rationale.

## 9. Java 17: Checking Keys and Dependencies in a Batch

SQL excels at warehouse-scale checks. When receiving a moderate batch in Java, keys and dependencies can be aggregated for early detection. The snippet below uses **Java 17** `record`s and standard collections:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class OrderLineProfiler {
    record Line(String orderId, Integer lineNo, String customerId) {}
    record BusinessKey(String orderId, Integer lineNo) {}

    static List<String> profile(List<Line> rows) {
        List<String> findings = new ArrayList<>();
        Map<BusinessKey, Integer> keyOccurrences = new HashMap<>();
        Map<String, Set<String>> customersByOrder = new HashMap<>();
        int missingCustomerRows = 0;

        for (int i = 0; i < rows.size(); i++) {
            Line line = rows.get(i);
            String orderId = normalize(line.orderId());
            String customerId = normalize(line.customerId());

            if (orderId == null || line.lineNo() == null
                    || line.lineNo() <= 0) {
                findings.add("INVALID_KEY row=" + i);
                continue;
            }

            BusinessKey key = new BusinessKey(orderId, line.lineNo());
            keyOccurrences.merge(key, 1, Integer::sum);

            if (customerId == null) {
                missingCustomerRows++;
            } else {
                customersByOrder
                    .computeIfAbsent(orderId, ignored -> new HashSet<>())
                    .add(customerId);
            }
        }

        keyOccurrences.forEach((key, occurrences) -> {
            if (occurrences > 1) {
                findings.add("DUPLICATE_KEY " + key
                    + " occurrences=" + occurrences);
            }
        });
        customersByOrder.forEach((orderId, customers) -> {
            if (customers.size() > 1) {
                findings.add("FD_CONFLICT order_id=" + orderId
                    + " known_customer_variants=" + customers.size());
            }
        });
        findings.add("MISSING_CUSTOMER_ROWS=" + missingCustomerRows);
        return findings;
    }

    private static String normalize(String value) {
        if (value == null) return null;
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
```

This is an **intra-batch profiling example**, not a complete quality validator:

- Rows **missing key parts** are flagged `INVALID_KEY` and skipped from key/FD stats. In production, persist exclusion counts and reasons so denominators stay transparent.
- `FD_CONFLICT` reports **multiple known customer IDs** on the same order without picking a winner. Missing `customer_id` must be evaluated against walk-in rules separately.
- If the same business key arrives in **two different batches**, per-batch checks miss cross-batch duplicates. Check target state, unique indexes, or idempotent `upsert` across the full scope.
- `HashMap` and `HashSet` keep state in memory and do not scale directly to hundreds of millions of rows. At scale, prefer distributed SQL, unique indexes, streaming state stores, or appropriate profiling algorithms.
- Normalization rules (`trim`, casing) must match the contract. `String.trim()` does not cover every Unicode whitespace character; never conflate codes that the source treats as distinct.

## 10. Interpreting Findings to Address Root Causes

| Finding | Possibilities to check | Remediation direction |
| --- | --- | --- |
| Duplicate `(order_id, line_no)` in snapshot | Batch replay, non-idempotent load, 1-to-many `JOIN`, wrong key mapping, duplicate source | Check source, `run_id`, ingest history, record ordering, and upsert strategy; quarantine or reprocess per policy. |
| Non-unique `order_id` | Table is genuinely line-item grain with multiple products, or wrong grain | Verify grain first; never flag errors solely because `order_id` repeats. |
| One `order_id` has multiple `customer_id`s | Bad join, merged tenants, historical ownership change, unstable source IDs, bad data | Partition by tenant/version/as-of; reconcile with authoritative source, confirm FD, and fix logic. |
| Many empty `customer_id`s | Guest checkout, incomplete enrichment stream, sync failure | Classify per policy; report completeness errors and undecidable cases separately. |
| `product_id → product_name` violated | Renames, translations, historical records, manual entry errors | Add `language_code` and version to context, or fix source if genuinely wrong. |
| Line item lacks parent order | Parent table lag, deleted data, wrong source/tenant, corrupted key | Check watermarks, ingest schedules, authoritative source; re-check after grace window before concluding. |
| Distinct key count plunges by day | Missing batch, grain shift, genuine business drop | Reconcile run schedules, upstream sources, partitions, and temporal distributions. |

**Find root cause before auto-fixing:** Never randomly delete one duplicate row, pick `MAX(customer_id)` as the canonical customer, or fill blank keys with random numbers and declare data clean. Those shortcuts hide violations and corrupt order counts, revenue, or table joins.

### 10.1. Turning Findings into Operational Rules

Illustrative rule set for the snapshot:

| Rule ID | Applicable rule | Metrics to persist | Response |
| --- | --- | --- | --- |
| `KEY_NOT_NULL_V1` | `order_id` and `line_no` present; `line_no > 0` | Missing/invalid key rows over total rows | Quarantine rows, request source fix. |
| `KEY_UNIQUE_V1` | `(order_id, line_no)` unique in snapshot per agreed source/tenant | Duplicate groups, excess rows, and total rows | Block target load or enforce contract idempotency. |
| `ORDER_CUSTOMER_FD_V1` | For each `order_id`, all **known** `customer_id`s must match | Conflicting groups / groups with evidence; missing Y count separately | Reconcile, quarantine conflicts; never pick majority value automatically. |
| `ORDER_CURRENCY_FD_V1` | One `currency_code` per order within agreed scope | Orders with multiple currencies, missing rate | Verify order semantics and financial source. |
| `ORDER_PARENT_INCLUSION_V1` | Every line item has a parent order once watermark covers window | Orphan lines / eligible lines | Wait for timely arrival; alert/block if overdue. |

Persist at minimum `run_id`, `rule_id`, `rule_version`, `evaluated_at`, table version, partition/tenant scope, denominator, violations, insufficient-evidence count, affected row/group keys, and traceable evidence. Alert thresholds, blocking levels, and wait windows must reflect consumer risk—**do not copy numbers from this example**.

### 10.2. Pipeline Monitoring and Drift Over Time

Per batch or snapshot, monitor:

- Rate of missing key components, duplicate key groups, and excess duplicate rows.
- Number of **groups with sufficient evidence** to test FDs and groups with conflicting dependent values.
- Newly proposed vs. unapproved key/FD hypotheses; rule violation counts.
- Shifts in cardinality, rows/order, `NULL` rates, and distributions by day/source.
- Data freshness, parent/child watermarks, failed/retried ingestion runs.
- Time from detection to resolution, backlog of records needing replay, and post-backfill stability.

In particular, when **no data arrives**, duplicate checks return 0 violating rows and can falsely look "green." Always check record counts, expected arrivals, run schedules, and source status; **0 errors on 0 records** does not mean good quality.

## 11. Practice: Discovering and Confirming Hypotheses

### Exercise 1 — Candidate Keys

On the sample table in Section 2:

1. Check `order_id`, `line_no`, and `(order_id, line_no)` using `GROUP BY/HAVING` queries.
2. State the duplicate key group count and excess row count for the composite key.
3. Explain why the composite key **currently fails** on the sample yet **remains a meaningful hypothesis** given the stated grain.
4. If a `source_system` column is added and two sources issue overlapping `order_id`s, how must the system-wide key be adjusted?

**Hints:** `order_id` and `line_no` each repeat validly on their own; O101–1 is a two-row duplicate group giving **1 duplicate key group and 1 excess row**; the cross-source key may require `(source_system, order_id, line_no)` if each source guarantees its own pair, after confirming no within-source ID collisions.

### Exercise 2 — Functional Dependencies

1. Check `order_id → customer_id` and `order_id → currency_code`.
2. Identify the group with a **known counterexample**, the group with only `NULL`, and non-conflicting cases.
3. If `customer_id` legitimately changes when order ownership is transferred, how should the **model or time scope** be revised?
4. Can we call `product_id → unit_price_minor` a guaranteed rule simply because there is no counterexample in 7 rows? Why?

**Hints:** O102 refutes `order_id → customer_id`; O103 lacks `customer_id` evidence and requires business rules to evaluate. `currency_code` values per `order_id` do not conflict in the sample. If ownership transfers exist, check within `(order_id, effective_version)` rather than claiming a timeless dependency. Never infer a product pricing rule from a 7-row sample.

### Exercise 3 — SQL/Java Practice

Suppose the pipeline receives O101–1 again in next day's batch, while neither batch individually contains duplicates. Explain how to run cross-batch checks to catch the issue, and why a fresh per-batch `HashSet` or per-file `GROUP BY` is insufficient.

Next:

- Add empty-`order_id` checks, string trimming, and `line_no > 0` validation in Java.
- Write SQL returning two lists: `order_id` groups with two or more **distinct known** customer IDs, and groups with empty `customer_id`s lacking known conflicts.
- Design a `run_id/rule_id/status/reason` result table separating `DATA_ERROR`, approved exceptions, and insufficient-evidence cases.
- Compute violation rates with **explicit denominators**, measure keyless rows separately, and report empty-batch status properly.

### Exercise 4 — True/False Reasoning

| Statement | Answer | Explanation |
| --- | --- | --- |
| "A column with 100% distinct values in a sample is definitely a candidate key for the entire system." | **False** | Duplicates may appear outside the sample, in another tenant, or in later batches. |
| "A composite candidate key must be minimal." | **True** | If removing one component preserves uniqueness, the original set is merely a superkey. |
| "If `order_id → customer_id`, then `customer_id → order_id`." | **False** | Functional dependencies are not symmetric. |
| "`COUNT(DISTINCT customer_id) = 1` guarantees no missing values." | **False** | `COUNT(DISTINCT)` skips `NULL`; there may be one known ID alongside many missing rows. |

## Key Takeaways

- Profiling results are **exploratory hypotheses** until verified against grain, full scope, and business owners.
- **Candidate keys** require uniqueness, minimality, and defined handling of nulls and normalization; surrogate keys do not prevent business-key duplicates.
- **Functional dependencies** expose intra-table inconsistencies, while **inclusion dependencies** and cross-column rules require dedicated checks accounting for lag and context.
- Profiling findings only create lasting value when **confirmed with the business**, implemented as SQL/Java rules, monitored per batch/pipeline, linked to traceable error handling, and re-verified whenever data sources change.

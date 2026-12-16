# Measuring Duplicate Rate and Duplicate Record Group Counts

## Learning Objectives

After completing this lesson, learners can:

1. Establish **grain, business keys, time scope, and data versions** before calling a record a duplicate.
2. Distinguish **duplicate key groups**, **rows in duplicate groups**, **excess rows**, **unique key groups**, and their corresponding rates.
3. Define clear denominators; classify **missing keys**, **exact copies**, **same key with conflicting payload**, and **multiple valid versions**.
4. Write **PostgreSQL** queries to summarize duplicate groups, group-size distributions, row-level evidence, and per-source/partition metrics.
5. Use **Java 17+** to compute metrics at the right grain, preserve reproducibility, and classify groups needing investigation without arbitrarily deleting a record.
6. Integrate uniqueness controls into pipelines alongside **completeness, validity, accuracy, consistency, and timeliness**; design dashboards, alerts, and traceable remediation workflows.

**Context:** This lesson belongs to the **Uniqueness** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. Learners practice data profiling, rule/metric design, anomaly detection, error-record handling, and pipeline monitoring using SQL/Java.

Core point of this lesson: **"How many records are affected by duplication?"**, **"How many entity/event groups are duplicated?"**, and **"How many records exceed the allowed count?"** are **three distinct questions**. Calling all of them "duplicate rate" without definition leads teams to report three different numbers while thinking they are measuring the same metric.

## 1. Opening Scenario: One Table, Multiple Duplicate Counts

Suppose a transaction system expects **exactly one current record per `(tenant_id, transaction_id)`** in a finalized snapshot. After landing, the data contains:

| `row_id` | `tenant_id` | `transaction_id` | `amount_vnd` | Illustrative Notes |
| ---: | --- | --- | ---: | --- |
| 1 | A | T-01 | 100000 | Group T-01 |
| 2 | A | T-01 | 100000 | Group T-01 |
| 3 | A | T-01 | 100000 | Group T-01 |
| 4 | A | T-01 | 100000 | Group T-01 |
| 5 | A | T-02 | 200000 | Group T-02 |
| 6 | A | T-02 | 200000 | Group T-02 |
| 7 | A | T-02 | 210000 | Group T-02, differing value |
| 8 | A | T-03 | 50000 | Single record |
| 9 | A | T-04 | 60000 | Single record |
| 10 | A | T-05 | 70000 | Single record |
| 11 | A | T-06 | 80000 | Single record |
| 12 | A | T-07 | 90000 | Single record |

Under the **approved business key**, there are two **duplicate groups**:

- `(A, T-01)` has **4 rows**.
- `(A, T-02)` has **3 rows**.

The remaining five keys have one row each. Summary:

| Quantity | Value | Interpretation |
| --- | ---: | --- |
| Eligible records for key evaluation (`N`) | 12 | Total rows in the evaluation set |
| Distinct key groups (`K`) | 7 | 7 distinct business key values |
| **Duplicate groups** (`D`) | 2 | 2 keys appearing at least twice |
| **Rows in duplicate groups** (`R_dup`) | 7 | 4 rows T-01 + 3 rows T-02 |
| **Excess rows** (`E`) | 5 | `(4-1)+(3-1)=5` |
| Non-duplicate groups (`S`) | 5 | 5 keys appearing only once |

All three rate measurements are valid **if named accurately**:

\[
\text{Duplicate-group rate}=\frac{D}{K}=\frac27\approx28.57\%.
\]

\[
\text{Rows-in-duplicate-groups rate}
=\frac{R_{\mathrm{dup}}}{N}=\frac7{12}\approx58.33\%.
\]

\[
\text{Excess-row rate}=\frac{E}{N}=\frac5{12}\approx41.67\%.
\]

**58.33% does not mean 58.33% of rows must be deleted.** Within duplicate groups, one record **may** be retained as representative if there is a policy for picking the trustworthy record. The excess count beyond "one row/key" is **5**, yet **you are not automatically allowed to delete all 5**: group T-02 has conflicting data and requires investigating which value is authoritative.

## 2. Defining "Duplicate" Always Binds to Grain and Business Rules

**Uniqueness** is a quality property dependent on **scope**: within the evaluated set of objects, how many times may each key or entity appear per contract?

These examples show no universal duplicate key exists:

| Table / Stream | Desired Grain | Common Checked Key | Cases Where Multiple Occurrences Can Be Valid |
| --- | --- | --- | --- |
| `orders_current` | One current row / order / tenant | `tenant_id + order_id` | Multiple snapshots at different timestamps, **not** within one snapshot |
| `payment_events` | One unique event emitted by producer | `producer_id + event_id` | One transaction has multiple distinct events |
| `payment_transactions` | One current state / transaction | `tenant_id + transaction_id` | Multiple payment attempts require `payment_attempt_id` or a different grain |
| `order_lines` | One item line / order | `order_id + line_id` | Same `sku` across multiple lines is valid if `line_id` differs |
| `customer_history` (SCD Type 2) | One **effective version** / customer | `customer_id + valid_from` or surrogate version ID | Multiple historical versions of the same customer |
| `sensor_readings` | One reading / device / timestamp / sensor type | `device_id + sample_at + metric_code` | Same timestamp for different metrics |
| `invoice_line_items` | One invoice line | `invoice_id + line_no` | Same product on multiple lines if permitted by contract |

**Foundational rule:** *You cannot measure duplicate rates accurately without defining "what one thing may appear only once."*

### 2.1. Scenario: One Event Arriving Multiple Times

A message broker can redeliver the same event when a consumer retries. If landing stores both deliveries with the same `event_id`, this may be a **delivery duplicate**, while the producer emitted only one event. Another field like `attempt_no` or `delivered_at` may differ between deliveries.

Depending on the goal:

- In a **raw delivery log**, two receipts can be **two valid operational records**, needed to track retries.
- In a **canonical event table**, two rows sharing `event_id` are usually a **uniqueness error** if the contract demands one row per event.
- In a **current state table**, multiple records sharing `transaction_id` can result from non-idempotent replays, or from intentionally storing multiple versions while forgetting to include `version_id` in the grain.

Never delete raw records merely because two rows look alike. Establish the **data layer** and **contracted uniqueness condition**.

### 2.2. Scenario: Same Key, Different Payload

In the opening example, T-02's three rows have `amount_vnd` values 200,000, 200,000, and 210,000. Those are **not simply three copies**. Possibilities include:

- The 210,000 record is a **later effective adjustment** where the table omitted version tracking.
- Data was **partially overwritten** during a job retry.
- The producer reused an event key with differing content, violating the contract.
- Differences stem from inconsistent **units or transformations**.

Counting duplicate groups only detects a **cardinality** problem. Detecting conflicting payloads requires additional consistency/accuracy rules, versioning, event provenance, and evidence. **Never pick `MIN(amount)`, `MAX(amount)`, or the latest row as truth without a policy.**

## 3. Four Kinds of "Duplication" to Separate During Profiling

| Kind | Concept | Actionability |
| --- | --- | --- |
| **Exact row duplicate** | Business fields and keys match within the same scope | May be a replay; still check metadata and history before deduplicating |
| **Duplicate key, same payload** | Same unique key, same canonicalized payload | Suspected replay/idempotency issue, though hash or canonicalization requires validation |
| **Duplicate key, conflicting payload** | Same unique key yet at least one attribute differs | Investigate version, updates, authoritative source; do not auto-delete |
| **Potential duplicate entity** | Different keys yet possibly representing the same person/entity | Entity resolution / fuzzy matching problem; not yet proven duplicate |

For instance, two customers `customer_id=C-1` and `C-2` sharing a full name is **insufficient** to conclude they are the same person. Conversely, the same `order_id=123` in two different tenants cannot be treated as duplicate if IDs are unique per tenant. **Duplicate-key detection** checks a formal constraint; **potential-duplicate detection** is candidate analysis requiring a verification workflow.

### 3.1. "Physical Row" Differs from "Logical Entity"

A post-`JOIN` table can hold multiple rows for one transaction simply because it joined one-to-many tables. Counting `COUNT(*)` on the join output measures **rows produced by the join**, not necessarily source transactions.

For example, an order has 3 line items and 2 promo codes; directly joining both child tables can generate **6 rows for one order**. That may be a join-modeling bug, not six repeated order records at the source. Measure uniqueness **before** joins or regroup at the published grain.

## 4. Metric Framework: From Group Counts to Excess Rows

Consider the set of **evaluation-eligible** records after fixing snapshot, grain, and scope. Suppose there are `K` distinct keys, each key group has size `n_i ≥ 1`, and:

\[
N=\sum_{i=1}^{K}n_i.
\]

Definitions:

\[
D=\sum_{i=1}^{K}\mathbb{1}(n_i\ge2)
\quad \text{(duplicate key group count)}.
\]

\[
R_{\mathrm{dup}}=
\sum_{i:n_i\ge2}n_i
\quad \text{(rows in duplicate groups)}.
\]

\[
E=\sum_{i=1}^{K}\max(n_i-1,0)
=N-K
\quad \text{(excess rows beyond one row/key)}.
\]

\[
S=\sum_{i=1}^{K}\mathbb{1}(n_i=1)
=K-D.
\]

Because every duplicate group has one representative in **count terms**, an important invariant holds:

\[
\boxed{R_{\mathrm{dup}}=E+D}.
\]

In automated checks, if `rows_in_duplicate_groups ≠ excess_rows + duplicate_groups`, the aggregation code is likely using **inconsistent denominators** or double-counting groups.

### 4.1. Five Metrics to Name Distinctly

| Metric | Formula | Meaning |
| --- | --- | --- |
| `duplicate_group_count` | `D` | How many keys repeated |
| `rows_in_duplicate_groups` | `R_dup` | How many rows sit inside repeated groups |
| `excess_row_count` | `E=N-K` | How many rows exceed the one-row/key quota |
| `duplicate_group_rate` | `D/K` | Proportion of **key groups** with more than one row |
| `rows_in_duplicate_groups_rate` | `R_dup/N` | Proportion of **rows** sitting in duplicate groups |
| `excess_row_rate` | `E/N` | Proportion of excess rows over evaluated rows |
| `unique_key_ratio` | `K/N` | Ratio of distinct keys to rows; `1 - excess_row_rate` |

**Warning on `unique_key_ratio`:** It is not equivalent to "percentage of non-duplicate records," because `K` includes **keys of duplicate groups too**. The proportion of rows in singleton groups (size 1) is `S/N`. In our 12-row example: `K/N=7/12≈58.33%` whereas `S/N=5/12≈41.67%`.

### 4.2. What If There Are Zero Groups or Zero Rows?

- If `N=0`, `K=0`, `D=0`, the **counts** remain 0. However, `E/N` and `D/K` are **undefined**; never convert them to "100% uniqueness pass."
- If `N>0` and every key appears once, `D=R_dup=E=0`; all duplicate rates are 0%.
- If one key has `100` rows while every other key has one row, `D` may be just 1 while `E` and `R_dup` are large. Hence both **group count** and **affected row count** are needed.

### 4.3. Two Datasets with Equal Excess Rows Yet Different Dispersion

Dataset A has **one group of size 6** plus singleton groups. Dataset B has **five groups of size 2** plus singleton groups. Both can share `E=5` given matching totals, yet:

- Dataset A: `D=1`, fault concentrated on one key; possibly one event replayed repeatedly.
- Dataset B: `D=5`, fault spread across many keys; possibly a stream-wide idempotency bug.

Looking only at `excess_row_rate` hides the nature of the incident. Also measure:

- **Group-size distribution**: how many groups of size 2, 3, 4, …?
- **`max_duplicate_group_size`**: how many rows are in the largest group?
- **`p95_duplicate_group_size`** across **duplicate groups** if there are enough groups for a meaningful percentile.
- **Top groups by scale and impact** (monetary value, business priority), not just row count.

## 5. Scope and Denominator: Wrong Here Means Every Rate Is Wrong

A metric should be anchored by a context tuple:

```text
dataset + snapshot_id + grain + business_key
+ source_system/tenant + business_window
+ inclusion_policy + normalization_version
+ rule_id/rule_version + as_of
```

### 5.1. Selecting the Full Set at the Right Point in Time

In a table storing multiple snapshots, running `COUNT(*)` over **all history** makes orders appear repeated over time even if every individual snapshot is completely unique. If the rule is "each order has one row **in the current snapshot**," filter `snapshot_id` before grouping keys.

Conversely, if the rule is "a producer event ID must not be reused **across all history**," grouping only within each daily partition can **miss cross-day duplicates**. The inspection window must match the **key's uniqueness scope**.

### 5.2. Selecting the Composite Key

`transaction_id='T-101'` may be used by both tenant A and tenant B. If the contract specifies uniqueness by `(tenant_id, transaction_id)`, grouping by `transaction_id` alone creates false duplicate groups.

Conversely, accidentally adding `ingested_at` or `row_id` into the business key gives every replay a new key, making duplicate groups vanish. The key must represent the **logical identity required to be unique**, excluding attributes regenerated on every receipt.

### 5.3. Missing Keys Are Not One Giant Duplicate Group

SQL `GROUP BY` collapses `NULL` values into one group for grouping purposes. Yet two rows with `transaction_id=NULL` are **insufficient proof** that they are the same transaction. They could be two distinct transactions both missing an ID.

Proper design:

- Records missing key components go into **`INCOMPLETE_KEY`** or a separate completeness rule.
- The **`eligible_rows`** set includes only rows with keys usable per contract.
- Count `incomplete_key_rows` and publish `key_coverage=eligible_rows/target_rows`.
- Compute `D, R_dup, E` only over eligible-key rows; never lump all `NULL`s into a "duplicate group."
- If the contract permits null in part of a key with a **dedicated equivalence rule**, document that rule explicitly rather than relying on SQL's default behavior.

For example, in a 1,000-row batch, 20 rows lack `transaction_id` and 980 rows have complete keys. If excess rows among the 980 rows is 10, publish `excess_row_rate=10/980≈1.02%` **on eligible rows**, alongside `key_coverage=980/1000=98%`. Do not report `10/1000` and mask the 20 unevaluable rows.

### 5.4. Key Normalization Can Change Counts

Pairs like `"tx-01"`/`"TX-01"`, `"00123"`/`"123"`, `"Á"`/`"A"`, `"TX-01 "`/`"TX-01"` **can be identical or distinct identifiers** depending on the contract. Over-aggressive normalization fabricates duplicates; skipping normalization when required by contract misses logical duplicates.

Retain `raw_key` and `canonical_key` along with `normalization_version`. Normalize only by rules approved by the owner; never strip diacritics/leading zeros/case merely to reduce distinct key counts.

## 6. Designing Evidence-Backed Evaluation Outputs

Rather than returning only `is_duplicate=true`, a rule should emit results at **two grains**:

1. **`KEY_GROUP`**: one result per key with `group_size>=2`, including row count, excess rows, and payload classification.
2. **`ROW`**: which rows belong to the duplicate group, referencing the group ID and position in a stable order.

Example group result:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE",
  "rule_version": "1.2.0",
  "dimension": "UNIQUENESS",
  "source_system": "payment-cdc",
  "dataset": "payment_current_snapshot",
  "snapshot_id": "payment-snap-20261210-1200",
  "scope_type": "KEY_GROUP",
  "scope_key": {"tenant_id": "A", "transaction_id": "T-02"},
  "group_size": 3,
  "excess_rows": 2,
  "outcome": "FAIL",
  "reason_code": "DUPLICATE_BUSINESS_KEY",
  "payload_relation": "CONFLICTING_PAYLOAD_REQUIRES_REVIEW",
  "evidence_row_refs": ["row-5", "row-6", "row-7"],
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "remediation_state": "OPEN"
}
```

If payloads are sensitive, do not dump raw customer data into public evidence; store only `row_ref`, field paths, difference flags, metadata, and links to an access-controlled evidence store. Never label a specific row as the "bad row" without criteria confirming which record is representative.

### 6.1. Batch-Level Result

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE",
  "scope_type": "DATASET",
  "snapshot_id": "payment-snap-20261210-1200",
  "target_rows": 12,
  "eligible_rows": 12,
  "incomplete_key_rows": 0,
  "distinct_key_groups": 7,
  "duplicate_group_count": 2,
  "rows_in_duplicate_groups": 7,
  "excess_row_count": 5,
  "duplicate_group_rate_pct": "28.57",
  "rows_in_duplicate_groups_rate_pct": "58.33",
  "excess_row_rate_pct": "41.67",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "FAIL"
}
```

These illustrative figures apply only to the **12-row example set**; production systems must also store `source_commit_id`, window, source manifest, canonicalization version, and record inclusion/exclusion conditions.

## 7. PostgreSQL: Data Profiling Counts by Key

Suppose the landing table is managed by snapshot:

```text
payment_current_snapshot(
    row_id BIGINT PRIMARY KEY,
    snapshot_id TEXT NOT NULL,
    source_system TEXT,
    tenant_id TEXT,
    transaction_id TEXT,
    payment_status TEXT,
    amount_vnd NUMERIC(18,0),
    payload_fingerprint TEXT,
    source_event_version BIGINT,
    received_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ
)
```

**Assumptions:** Each snapshot expects one current record per `(tenant_id, transaction_id)` pair **across the entire snapshot**, without adding `source_system` to the grouping if IDs are not defined unique per source. `row_id` is a physical identifier and must not be used to determine business uniqueness. `payload_fingerprint` is only an auxiliary signal on versioned normalized payloads; matching fingerprints do not prove two records are certainly the same event.

### 7.1. Classifying Missing Keys Before Grouping

```sql
-- PostgreSQL. Finalized snapshot, selected at a fixed cutoff.
WITH scoped AS (
    SELECT *
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
)
SELECT
    source_system,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR transaction_id IS NULL
           OR BTRIM(transaction_id) = ''
    ) AS incomplete_key_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND transaction_id IS NOT NULL
          AND BTRIM(transaction_id) <> ''
    ) AS eligible_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
              AND transaction_id IS NOT NULL
              AND BTRIM(transaction_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS key_coverage_pct
FROM scoped
GROUP BY source_system
ORDER BY source_system;
```

**Note:** Grouping here by `source_system` diagnoses **missing-key levels**. If `(tenant_id,transaction_id)` is unique only **within each `source_system`**, expand the uniqueness key to `(source_system,tenant_id,transaction_id)`. If the key is unique across the **entire store**, **do not include `source_system` in the group key** when computing duplicate groups, or you may miss keys erroneously reused across two sources.

`BTRIM` detects empty or space-only strings per the contract's assumption. If tabs or other Unicode characters must be handled, align validation/normalization across both SQL and Java; never assume whitespace definitions match across runtimes.

### 7.2. Querying Duplicate Groups, Excess Rows, and All Three Rates

```sql
WITH scoped AS (
    SELECT row_id, tenant_id, transaction_id, source_system
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
key_groups AS (
    SELECT
        tenant_id,
        transaction_id,
        COUNT(*) AS group_size
    FROM eligible
    GROUP BY tenant_id, transaction_id
),
agg AS (
    SELECT
        COUNT(*) AS distinct_key_groups,
        COALESCE(SUM(group_size), 0) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE group_size >= 2
        ) AS duplicate_group_count,
        COALESCE(SUM(group_size) FILTER (
            WHERE group_size >= 2
        ), 0) AS rows_in_duplicate_groups,
        COALESCE(SUM(group_size - 1), 0) AS excess_row_count,
        COALESCE(MAX(group_size), 0) AS max_group_size
    FROM key_groups
)
SELECT *,
    ROUND(
        100.0 * duplicate_group_count
        / NULLIF(distinct_key_groups, 0), 2
    ) AS duplicate_group_rate_pct,
    ROUND(
        100.0 * rows_in_duplicate_groups
        / NULLIF(eligible_rows, 0), 2
    ) AS rows_in_duplicate_groups_rate_pct,
    ROUND(
        100.0 * excess_row_count
        / NULLIF(eligible_rows, 0), 2
    ) AS excess_row_rate_pct,
    (rows_in_duplicate_groups =
        excess_row_count + duplicate_group_count)
        AS duplicate_count_identity_holds
FROM agg;
```

**How to read this:**

- `key_groups` has one row per **valid key**, with `group_size` as physical row count.
- `duplicate_group_count` counts **how many keys have `group_size>=2`**.
- `rows_in_duplicate_groups` sums **all** rows of duplicate groups, including the one row that might be kept as representative.
- `excess_row_count` sums `group_size - 1` across **every group**; singleton groups contribute 0.
- `max_group_size` helps spot replays concentrated on a single key.
- `NULLIF` keeps rates `NULL` when denominators are 0; an empty batch does not turn into "100% pass."
- The final condition is an **invariant self-check on the measurement itself**, which must be `true` when CTEs are consistent.

If the dataset has **20 missing-key rows**, these three rates **exclude those 20 rows**. Pair with `key_coverage` from Query 7.1 to avoid misleading readers into thinking the whole dataset passed uniqueness evaluation.

### 7.3. Listing Largest Duplicate Groups

```sql
WITH eligible AS (
    SELECT *
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id,
    transaction_id,
    COUNT(*) AS group_size,
    COUNT(*) - 1 AS excess_rows,
    COUNT(DISTINCT payload_fingerprint)
        AS nonnull_fingerprint_count,
    COUNT(*) FILTER (
        WHERE payload_fingerprint IS NULL
    ) AS missing_fingerprint_rows,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM eligible
GROUP BY tenant_id, transaction_id
HAVING COUNT(*) >= 2
ORDER BY group_size DESC, tenant_id, transaction_id
LIMIT 100;
```

**Note:** `COUNT(DISTINCT payload_fingerprint)` **ignores NULL**. If `nonnull_fingerprint_count=1` yet some rows have `payload_fingerprint IS NULL`, there is insufficient evidence to claim all records share the same payload. Even when all fingerprints match, proper canonicalization/version/hashing must be verified before classifying them as exact duplicates. `first_received_at` and `last_received_at` show the redelivery time span, not proof that records were generated twice at the producer.

### 7.4. Group-Size Distribution

```sql
WITH eligible AS (
    SELECT tenant_id, transaction_id
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
group_sizes AS (
    SELECT tenant_id, transaction_id,
           COUNT(*) AS group_size
    FROM eligible
    GROUP BY tenant_id, transaction_id
)
SELECT
    group_size,
    COUNT(*) AS number_of_key_groups,
    SUM(group_size) AS rows_covered,
    SUM(group_size - 1) AS excess_rows_covered
FROM group_sizes
GROUP BY group_size
ORDER BY group_size;
```

For example, one row `group_size=4, number_of_key_groups=1` and one row `group_size=3, number_of_key_groups=1`; singleton groups produce `group_size=1, number_of_key_groups=5`. This distribution detects shifts in failure structure even when overall summary rates appear nearly unchanged.

## 8. PostgreSQL: From Duplicate Groups to Row-Level Evidence

To let operators locate **specific rows** without inflating counts, use window functions:

```sql
WITH eligible AS (
    SELECT
        row_id,
        tenant_id,
        transaction_id,
        source_system,
        amount_vnd,
        payment_status,
        payload_fingerprint,
        source_event_version,
        received_at
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
ranked AS (
    SELECT e.*,
        COUNT(*) OVER (
            PARTITION BY tenant_id, transaction_id
        ) AS group_size,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, transaction_id
            ORDER BY received_at NULLS LAST, row_id
        ) AS position_in_group
    FROM eligible AS e
)
SELECT
    row_id,
    tenant_id,
    transaction_id,
    source_system,
    group_size,
    group_size - 1 AS group_excess_rows,
    position_in_group,
    source_event_version,
    received_at,
    payload_fingerprint
FROM ranked
WHERE group_size >= 2
ORDER BY tenant_id, transaction_id, position_in_group;
```

**Point to understand accurately:** `position_in_group=1` is a position **under a technical ordering** inside the snapshot; **it does not prove that row is the right or authoritative record to keep**. A later-arriving event can be a more valid business version; an early-received row can hold a bad payload. `ROW_NUMBER` makes evidence ordering reproducible, yet it **is not a dedup/data-repair policy**.

### 8.1. Building Group and Row-Count Evidence Without Logging Sensitive Payloads

If a duplicate group has millions of replays, do not stuff every `row_id` into one JSON blob or log. Store **group ID, total rows, reference ID to the detail table**, and optionally a few sample rows:

```sql
WITH ranked AS (
    SELECT
        row_id, tenant_id, transaction_id,
        COUNT(*) OVER (
            PARTITION BY tenant_id, transaction_id
        ) AS group_size,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, transaction_id
            ORDER BY row_id
        ) AS sample_rank
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id, transaction_id,
    MAX(group_size) AS group_size,
    MAX(group_size) - 1 AS excess_rows,
    ARRAY_AGG(row_id ORDER BY row_id)
        FILTER (WHERE sample_rank <= 3) AS sampled_row_refs
FROM ranked
WHERE group_size >= 2
GROUP BY tenant_id, transaction_id
ORDER BY group_size DESC, tenant_id, transaction_id;
```

**Limitation:** three `row_id`s are only a **purposive sample**, not statistically representative of all payloads in the group. Even when storing `sampled_row_refs`, maintain access-controlled lookup of the **entire group** for incident handling. In multi-tenant or sensitive-data environments, restrict `transaction_id` visibility and lookup permissions by `tenant_id`.

## 9. Identifying Identical Copies vs. Same Key with Conflicts

An essential part of uniqueness reporting is **classifying duplicate groups before selecting a remediation strategy**.

| Group | Indicative Signals | Do Not Jump to Conclusions |
| --- | --- | --- |
| `POSSIBLE_REDELIVERY` | Same key, same `producer_event_id`, same versioned fingerprint | Not yet enough to delete raw delivery logs |
| `CONFLICTING_VALUES` | Same key yet differing amount/status or payload version | Cannot immediately know which side is right |
| `MULTIPLE_VERSIONS` | Same ID yet differing `version_id`/`valid_from` | May be valid if the table is historical |
| `KEY_REUSE` | Same key yet differing producer metadata or entity | May violate the identity contract |
| `UNCERTAIN_PAYLOAD` | Missing fingerprint or unknown canonicalization process | Do not call it an "exact duplicate" |

### 9.1. Example: Checking Amount Conflicts

```sql
WITH eligible AS (
    SELECT tenant_id, transaction_id, amount_vnd, payment_status
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id, transaction_id,
    COUNT(*) AS group_size,
    COUNT(DISTINCT amount_vnd)
        AS distinct_nonnull_amounts,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL)
        AS missing_amount_rows,
    COUNT(DISTINCT payment_status)
        AS distinct_nonnull_statuses,
    COUNT(*) FILTER (WHERE payment_status IS NULL)
        AS missing_status_rows
FROM eligible
GROUP BY tenant_id, transaction_id
HAVING COUNT(*) >= 2
ORDER BY group_size DESC, tenant_id, transaction_id;
```

**Do not treat `COUNT(DISTINCT amount_vnd)=1` as proof of identical payloads** when rows have `amount_vnd=NULL`, since `COUNT(DISTINCT)` ignores nulls. Even when all amounts match, other fields like currency, status, or source version may differ. For stronger proof, compare the **semantic field set** using a versioned normalization and secure evidence store.

### 9.2. If the Grain Is an SCD Type 2 History Table

In a customer history table, two rows sharing `customer_id` with different `valid_from` values are normally allowed to coexist. Appropriate rules may be:

- **Unique `(customer_id, valid_from)`** in the version store.
- **Exactly one current record** at a given `as_of`, if the contract disallows multiple concurrent versions.
- **Non-overlapping `[valid_from,valid_to)` intervals** for the same customer if history allows only one value at a time.

These are three **distinct** rules. Seeing two rows share `customer_id` is insufficient to call them duplicates; you must know **grain, version, and effective time**.

## 10. Java 17+: Computing Full Group and Excess Row Metrics

The example below implements the `N, K, D, R_dup, E` formulas from a record set of **one finalized snapshot**. The code uses Java `record`s and `Map<Key,List<Row>>` to group by composite key. Missing-key rows are counted separately rather than collapsed into one duplicate group.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class DuplicateMetrics {
    record Key(String tenantId, String transactionId) {}

    record Row(
        long rowId,
        String tenantId,
        String transactionId,
        String payloadFingerprint
    ) {
        Key businessKey() {
            return new Key(tenantId, transactionId);
        }
    }

    enum GroupEvidence {
        CONSISTENT_FINGERPRINT,
        CONFLICTING_FINGERPRINT,
        FINGERPRINT_INCOMPLETE
    }

    record DuplicateGroup(
        Key key,
        long groupSize,
        long excessRows,
        GroupEvidence evidence,
        List<Long> rowRefs
    ) {}

    record Summary(
        long targetRows,
        long eligibleRows,
        long incompleteKeyRows,
        long distinctKeyGroups,
        long duplicateGroupCount,
        long rowsInDuplicateGroups,
        long excessRowCount,
        long maxGroupSize,
        List<DuplicateGroup> duplicateGroups
    ) {
        double duplicateGroupRatePct() {
            return distinctKeyGroups == 0 ? Double.NaN
                : 100.0 * duplicateGroupCount / distinctKeyGroups;
        }
        double rowsInDupGroupsRatePct() {
            return eligibleRows == 0 ? Double.NaN
                : 100.0 * rowsInDuplicateGroups / eligibleRows;
        }
        double excessRowRatePct() {
            return eligibleRows == 0 ? Double.NaN
                : 100.0 * excessRowCount / eligibleRows;
        }
    }

    static boolean missing(String keyPart) {
        return keyPart == null || keyPart.isBlank();
    }

    static Summary evaluate(List<Row> rows) {
        Objects.requireNonNull(rows);
        Map<Key, List<Row>> groups = new HashMap<>();
        long incomplete = 0;

        for (Row row : rows) {
            Objects.requireNonNull(row);
            if (missing(row.tenantId())
                    || missing(row.transactionId())) {
                incomplete++;
                continue;
            }
            groups.computeIfAbsent(
                row.businessKey(), ignored -> new ArrayList<>()
            ).add(row);
        }

        long eligible = rows.size() - incomplete;
        long duplicatedGroups = 0;
        long rowsInDuplicateGroups = 0;
        long excessRows = 0;
        long maxSize = 0;
        List<DuplicateGroup> duplicates = new ArrayList<>();

        for (Map.Entry<Key, List<Row>> entry : groups.entrySet()) {
            List<Row> groupRows = entry.getValue();
            long size = groupRows.size();
            maxSize = Math.max(maxSize, size);
            if (size < 2) {
                continue;
            }
            duplicatedGroups++;
            rowsInDuplicateGroups += size;
            excessRows += size - 1;

            Set<String> fingerprints = new HashSet<>();
            boolean hasMissingFingerprint = false;
            List<Long> rowRefs = new ArrayList<>();
            for (Row row : groupRows) {
                rowRefs.add(row.rowId());
                if (missing(row.payloadFingerprint())) {
                    hasMissingFingerprint = true;
                } else {
                    fingerprints.add(row.payloadFingerprint());
                }
            }
            rowRefs.sort(Long::compare);
            GroupEvidence evidence = hasMissingFingerprint
                ? GroupEvidence.FINGERPRINT_INCOMPLETE
                : (fingerprints.size() == 1
                    ? GroupEvidence.CONSISTENT_FINGERPRINT
                    : GroupEvidence.CONFLICTING_FINGERPRINT);
            duplicates.add(new DuplicateGroup(
                entry.getKey(), size, size - 1,
                evidence, List.copyOf(rowRefs)
            ));
        }
        duplicates.sort((a, b) -> {
            int bySize = Long.compare(b.groupSize(), a.groupSize());
            if (bySize != 0) return bySize;
            int byTenant = a.key().tenantId()
                .compareTo(b.key().tenantId());
            if (byTenant != 0) return byTenant;
            return a.key().transactionId()
                .compareTo(b.key().transactionId());
        });

        if (eligible - groups.size() != excessRows
                || rowsInDuplicateGroups
                   != excessRows + duplicatedGroups) {
            throw new IllegalStateException(
                "Duplicate count invariants violated"
            );
        }
        return new Summary(
            rows.size(), eligible, incomplete, groups.size(),
            duplicatedGroups, rowsInDuplicateGroups,
            excessRows, maxSize, List.copyOf(duplicates)
        );
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row(1, "A", "T-01", "same-01"),
            new Row(2, "A", "T-01", "same-01"),
            new Row(3, "A", "T-01", "same-01"),
            new Row(4, "A", "T-01", "same-01"),
            new Row(5, "A", "T-02", "same-02"),
            new Row(6, "A", "T-02", "same-02"),
            new Row(7, "A", "T-02", "different-02"),
            new Row(8, "A", "T-03", "h03"),
            new Row(9, "A", "T-04", "h04"),
            new Row(10, "A", "T-05", "h05"),
            new Row(11, "A", "T-06", "h06"),
            new Row(12, "A", "T-07", "h07")
        );
        Summary m = evaluate(rows);
        System.out.println(m.targetRows());            // 12
        System.out.println(m.distinctKeyGroups());     // 7
        System.out.println(m.duplicateGroupCount());   // 2
        System.out.println(m.rowsInDuplicateGroups()); // 7
        System.out.println(m.excessRowCount());         // 5
        System.out.printf("%.2f%%%n", m.excessRowRatePct());
        // 41.67%
    }
}
```

### Explaining Decisions in the Java Code

- `Key` is an immutable composite key. `rowId` serves only as an evidence reference, never entering the grouping key.
- Rows missing `tenantId` or `transactionId` go into `incompleteKeyRows` rather than collapsing into a null key.
- `eligibleRows=N`, `distinctKeyGroups=K`, and `excessRows=E` are cross-checked by **two invariants**, catching implementation bugs.
- `Double.NaN` on zero-denominator rates signals **undefined**, not 0% or 100%. The API layer should represent it as `null`/`NOT_EVALUABLE` rather than emitting JSON `NaN` if the serializer rejects special numbers.
- Fingerprint results are only **fingerprint comparison signals**. Matching fingerprints do not prove two payloads are completely identical or safe to delete; algorithm, canonicalization, version, and evidence provenance must be known.
- The example holds all `rowRef`s in memory for readability; at large scale, store lists in an access-controlled detail store and emit bounded group samples to dashboards.
- `HashMap` does not guarantee ordering; the code explicitly sorts groups by size/key and `rowRefs` by ID for deterministic output.
- The code **does not pick a "correct row to keep"** and never mutates/deletes data. That belongs to a separate remediation policy.

### 10.1. SQL and Java Equivalence Notes

The two engines can diverge during key normalization:

- SQL `BTRIM` strips spaces by default; Java `String.isBlank()` covers a different set of whitespace characters.
- PostgreSQL collation/case sensitivity depends on configuration; Java `String.equals` compares characters literally.
- One side groups on `tenant_id + transaction_id` while the other adds `source_system`.
- One side filters snapshot/cutoff after `GROUP BY` while the other filters before.
- One side accepts only `FINALIZED` records while the other includes unfinalized ones.

Therefore, use a **unified data contract**, boundary test datasets, and `rule_version`/`normalization_version`. If the two engines report different group counts, re-verify **grain, input set, and normalization** instead of picking one result by intuition.

## 11. Partitions, Streaming, and Uniqueness Over Time

### 11.1. Cross-Partition Duplicates

If a table is partitioned by `ingest_date` while `transaction_id` must be unique across the entire retention window, an event redelivered the next day lands in a different partition. Running:

```sql
GROUP BY ingest_date, tenant_id, transaction_id
```

can report **zero duplicates** within each day, even though the transaction was written twice across the store. You need a **unique key at the right scope**, such as a store-wide index/key state or cross-partition checks. If the constraint is only per business date, use `business_date` per contract rather than defaulting to `ingest_date`.

### 11.2. Incomplete Snapshots and Watermarks

In streaming, a late-arriving event can turn a group from size 1 to size 2. If a dashboard computes "duplicate groups today" over an open window, metrics can shift even though the pipeline introduced no new error. Store:

1. `event_time_window` and `processing_as_of`.
2. `watermark`/`grace_period` and late-event policy.
3. `source_snapshot_id` or `source_offset`, `target_snapshot_id`, `rule_version`.
4. Period state `OPEN`, `FINALIZED`, or `REVISED`.

Duplicate groups observed in an unfinalized batch can trigger early warnings, yet audit reports must be computed at the **approved cutoff**. If a backfill changes history, create a **new run/version**, keeping the original measurements and recording the revision reason.

### 11.3. Separating Volume Growth from Quality Degradation

When transactions grow 10x, `duplicate_group_count` may rise even as **`duplicate_group_rate` drops**. Conversely, one group replayed 10,000 times spikes `excess_row_rate` while `duplicate_group_count` increases by only 1. Monitor:

- **Counts** for incident workload to handle.
- **Rates** for relative trends as denominators change.
- **Group-size distribution** to distinguish concentrated vs. widespread faults.
- **Uniqueness evaluation coverage** to know what share of inputs had complete keys and were finalized.
- **Source/partition breakdown** to pinpoint root causes.

## 12. Defining a Results Schema and Monitoring Mechanism

Three layers can be stored:

```text
dq_uniqueness_runs(
    run_id,
    rule_id,
    rule_version,
    dataset,
    grain,
    snapshot_id,
    source_manifest_id,
    as_of,
    run_status,
    evaluated_at
)

dq_uniqueness_metrics(
    run_id,
    scope_type,
    scope_key,
    target_rows,
    eligible_rows,
    incomplete_key_rows,
    distinct_key_groups,
    duplicate_group_count,
    rows_in_duplicate_groups,
    excess_row_count,
    max_group_size
)

dq_duplicate_groups(
    run_id,
    rule_id,
    normalized_business_key_ref,
    group_size,
    excess_rows,
    payload_relation,
    evidence_ref,
    remediation_state
)
```

**Idempotent key:** each `(run_id,rule_id,scope_type,canonical_scope_key)` has **only one effective result**; a retry must overwrite the active attempt or create a controlled revision. Otherwise dashboards may recount the same group across runs and artificially inflate `D`. When comparing across snapshots, never sum `duplicate_group_count` across periods to infer unique keys ever duplicated across all history if the same key spans multiple snapshots.

### 12.1. Dashboard Metrics

| Metric Group | Meaning | Useful Breakdowns |
| --- | --- | --- |
| `target_rows` | Total rows in original scope | `snapshot_id`, source, business date |
| `eligible_rows` and `key_coverage` | How many rows have complete keys for evaluation | Source, schema version |
| `duplicate_group_count` | How many keys have more than one row | Tenant, source, partition |
| `rows_in_duplicate_groups` | How many rows sit inside duplicate groups | By impact severity |
| `excess_row_count` | How many rows exceed the one-row/key rule | By window / root cause |
| `duplicate_group_rate` | Duplicate key-group ratio | Trend comparison across snapshots sharing definition |
| `rows_in_duplicate_groups_rate` | Proportion of rows inside duplicate groups | Measures affected record blast radius |
| `excess_row_rate` | Proportion of excess rows | Observes replay/dedup volume needing handling |
| `max_group_size` / `group_size` distribution | Abnormally large groups and failure shape | Separates broad replays from looping single-key replays |
| `conflicting_payload_group_count` | Same-key groups with differing fingerprints/values | Needs version and integrity verification |
| `quarantine_backlog` | Groups awaiting remediation | With age, severity, and owner |

A dashboard should display **unit definitions, denominators, snapshot/cutoff, rule version, and scope** right beside each metric. For example:

> `DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE` v1.2.0 — finalized snapshot 12:00 — 100,000 input rows, 99,800 complete keys, 120 duplicate groups, 400 rows in duplicate groups, 280 excess rows. `excess_row_rate=280/99,800≈0.281%` over eligible keys; `key_coverage=99,800/100,000=99.8%`.

Since `400=280+120`, the counts are self-consistent. The report must also explicitly highlight the **200 incomplete-key rows** and never claim all 100,000 rows passed uniqueness checks.

### 12.2. Alerting and Severity Classification

An alerting policy might include:

- **Urgent alert** when the same `event_id` appears multiple times in a **finalized transaction table** with risk of multiplying amounts or creating duplicate shipments/transactions.
- **Quarantine conflicting groups** when one key carries two differing payloads; investigate version, producer, and authoritative source before deciding which record to keep.
- **Observational warning** for repeated retries in raw delivery logs if redelivery counts are high while the canonical table remains idempotent.
- **Track missing-key groups** separately, because they can mask uniqueness defects even when duplicate rates look low.

Thresholds like `0.1%` or `1%` are only examples; SLAs and responses must reflect **business severity**. In finance, **one duplicate record capable of double-posting money** can matter far more than thousands of validly replayed telemetry logs.

## 13. Remediating Duplicates: Measure First, Decide Later

A workflow should separate:

```mermaid
flowchart TD
    A["Snapshot + grain + key / cutoff"] --> B["Count groups by valid key"]
    B --> C["Metrics: D, R_dup, E, coverage"]
    C --> D["Evidence KEY_GROUP + ROW"]
    D --> E{"Classify group"}
    E -->|"Same payload / replay signs"| F["Check producer/consumer idempotency"]
    E -->|"Conflicting payload"| G["Investigate version, source, and contract"]
    E -->|"Multiple valid versions"| H["Redefine grain/history rule"]
    E -->|"Missing key"| I["Completeness rule + enrich ID"]
    F --> J["Remediate per approved policy"]
    G --> J
    H --> J
    I --> J
    J --> K["Backfill/idempotent reprocess"]
    K --> L["Re-evaluate + preserve history"]
```

### 13.1. Do Not Use `DELETE` or `DISTINCT` as a First Resort

`SELECT DISTINCT *` only eliminates rows matching across **all selected columns**; it misses same-key rows differing in `received_at` or `amount_vnd`. `DISTINCT ON (business_key)` picks one row by ordering; if that ordering is not backed by a verified policy, you risk **keeping the wrong record and destroying conflict evidence**.

A safer order of operations:

1. Establish the approved **business key and grain**.
2. Separate **replay duplicates** from **multiple valid versions**; inspect differing-payload groups.
3. Identify the **authoritative source** and representative-selection evidence (if needed).
4. Produce a **derived/deduplicated dataset or view** recording `survivor_rule_version` and `source_row_refs`; leave raw intact.
5. Quarantine groups lacking sufficient evidence instead of forcing them down to one row.
6. Fix root causes in ingestion/consumers (idempotency keys, unique constraints, partition keys, retries) to prevent recurrence.
7. Re-run measurements on the new snapshot, reporting **input quality** separately from **post-treatment quality**.

### 13.2. Excess Row Count Does Not Mean Rows to Delete

In a group of size 5, `E=4` means reducing to **one row/key** in a derived table requires **4 fewer rows**, *if* the contract truly specifies one record. It does **not** identify four specific `row_id`s safe to delete.

Without representative evidence, that group should remain `NEEDS_REVIEW`. If `event_id` was reused for **two genuinely distinct events**, the fix may be **correcting identity/grain**, not discarding data.

### 13.3. Controls at Source and Target

- **Unique keys/constraints** in the right places prevent multiple current records with the same key, while accounting for partition scope and status/soft-delete rules.
- **Idempotent consumers** use well-defined `producer_event_id`/`idempotency_key`; retries never multiply written outcomes.
- **MERGE/UPSERT** requires clear version conditions and conflict policies, never silently overwriting with the latest payload without checking ordering/update races.
- **CDC** requires managing sequences/offsets, retries, transaction boundaries, and snapshot cutovers; losing an offset also causes completeness defects.
- **Monitoring** remains necessary even with constraints: raw logs and staging jobs can still generate duplicates, or constraints may be disabled along certain load paths.

## 14. Pitfalls That Corrupt Duplicate Measurements

| Pitfall | Harm | How to Avoid |
| --- | --- | --- |
| Not defining grain | Labels valid multi-version history as duplicate | State entity/key, current vs. history |
| Using only `COUNT(*) - COUNT(DISTINCT id)` | Loses group counts and fault locations; NULL skews counts | Group by key; count `D`, `R_dup`, `E` separately |
| Calling `R_dup/N` the "rate to delete" | Overstates excess rows | Use `E/N` accurately for excess beyond quota |
| Calling `E/N` the "duplicate group rate" | Confuses rows with groups | Use `D/K` |
| Putting `row_id`/`ingested_at` into the key | Every replay gets a fresh key | Use stable business keys |
| Omitting `tenant_id` from the key | False duplicates across tenants | Composite keys aligned with the contract |
| `GROUP BY NULL` | Lumps all missing-key records into one duplicate group | Separate `INCOMPLETE_KEY` from eligible rows |
| Blindly `TRIM/UPPER` on all IDs | Creates false duplicates or strips leading zeros | Versioned canonicalization |
| Grouping by ingest date | Misses cross-day replays | Uniqueness scope matching the key |
| Grouping across all current snapshot history | False duplicates across snapshot versions | Filter to the right snapshot before grouping |
| Counting duplicates after a 1–n join | Multiplies technical rows into business errors | Measure before joins or at the right grain |
| Fixing via `DISTINCT *` | Masks exact replays while leaving differing payloads unresolved | Classify groups and retain evidence |
| Picking `MIN/MAX` as survivor | Can preserve wrong values | Authoritative source/version/cutoff |
| Counting affected records across multiple rules | Double-counts a single row | Distinct rows/groups at the right run/grain |
| Treating `N=0` rate as 100% | Reports "pass" despite zero data | `NULL` rate plus separate coverage/run-data check |
| Watching only group count `D` | One key replayed 10,000 times barely moves `D` | Monitor `R_dup`, `E`, `max_group_size` |
| Rate drops after quarantine | Hides input errors by changing the denominator | Report raw vs. after-treatment separately |
| Missing version/manifest | Hard to explain shifting numbers | Store snapshot, as-of, rule, and source lineage |

## 15. Case Study Exercise

An analytical warehouse stores **one current-state row / transaction / tenant** in an end-of-day snapshot. You receive the table:

| `row_id` | Tenant | Transaction | Amount VND | Payload fingerprint |
| ---: | --- | --- | ---: | --- |
| 1 | A | P-01 | 100000 | h1 |
| 2 | A | P-01 | 100000 | h1 |
| 3 | A | P-02 | 250000 | h2 |
| 4 | A | P-02 | 250000 | h2 |
| 5 | A | P-02 | 260000 | h3 |
| 6 | A | P-03 | 50000 | h4 |
| 7 | B | P-01 | 80000 | h5 |
| 8 | B | P-02 | 90000 | h6 |
| 9 | B | P-02 | 90000 | h6 |
| 10 | B | P-04 | 20000 | h7 |
| 11 | B | `NULL` | 30000 | h8 |
| 12 | A | `NULL` | 40000 | h9 |

Rule: `(tenant_id, transaction_id)` must be unique in the snapshot, ID fields are required; any record with `NULL` transaction ID has **insufficient key information to evaluate uniqueness**.

### Questions

1. Compute `target_rows`, `incomplete_key_rows`, `eligible_rows`, `distinct_key_groups`, `duplicate_group_count`, `rows_in_duplicate_groups`, `excess_row_count`.
2. Compute `key_coverage`, `duplicate_group_rate`, `rows_in_duplicate_groups_rate`, and `excess_row_rate`. State each denominator explicitly.
3. Group `(A,P-02)` has two fingerprints `h2` and `h3`; can you pick **250,000 VND** by majority vote and delete the 260,000 row? What else must you know?
4. Both rows of `(A,P-01)` share the same fingerprint. Can you conclude for certain they are two redeliveries of the same event? What metadata is needed to verify?
5. Why must `(A,P-01)` and `(B,P-01)` **not** be merged into one duplicate group?
6. If the table retains 30 historical snapshots where each transaction appears daily, what must you filter before grouping? When would you still need to check duplicates across snapshots?
7. Write SQL returning `group_size`, `excess_rows`, and `sampled_row_refs` for each duplicate group. Which data should be restricted in evidence?
8. A job joins each transaction with 3 line items; the output has 3 rows sharing the transaction ID. Is that a duplicate bug in the source transaction table? How do you verify?
9. A producer switches from uppercase to lowercase IDs after a release. When duplicate group counts change, how must canonicalization and versioning be checked?
10. After a backfill, a duplicate group no longer appears in the new snapshot. Should you delete the `FAIL` result from the old snapshot? Design `run_id`, `rule_version`, and remediation history.

### Reference Answers

Two rows with `transaction_id=NULL` are ineligible for grouping, so:

- `target_rows=12`, `incomplete_key_rows=2`, `eligible_rows=10`.
- Eligible keys are `(A,P-01)`, `(A,P-02)`, `(A,P-03)`, `(B,P-01)`, `(B,P-02)`, `(B,P-04)`, so `K=6`.
- Duplicate groups `(A,P-01)` size 2, `(A,P-02)` size 3, and `(B,P-02)` size 2. Hence `D=3`, `R_dup=2+3+2=7`, `E=(2-1)+(3-1)+(2-1)=4`.
- `key_coverage=10/12≈83.33%`.
- `duplicate_group_rate=3/6=50%`.
- `rows_in_duplicate_groups_rate=7/10=70%`.
- `excess_row_rate=4/10=40%`.
- Invariant check `R_dup=E+D`: `7=4+3`.

**Business conclusions:** Matching fingerprints are only a signal, insufficient to delete raw data; differing fingerprints on the same key require investigating version/authoritative source. Never merge across tenants, collapse nulls into one entity, or erase historical results after remediation. A dataset with a good uniqueness rate can still have missing keys, wrong amounts, or late data: track the **other quality dimensions** concurrently.

## Checklist Before Publishing Uniqueness Metrics

- [ ] Defined grain, business key, namespace/tenant, uniqueness scope, and data layer.
- [ ] Specified snapshot/partition/window, cutoff, finalized source state, and rule version.
- [ ] Separated missing-key rows from the eligible set and published `key_coverage`.
- [ ] Avoided using `row_id` or ingest timestamp as business key components if they change on retry.
- [ ] Defined key normalization policy and recorded `normalization_version`.
- [ ] Measured `N, K, D, R_dup, E` completely; verified `E=N-K` and `R_dup=E+D`.
- [ ] Reported `duplicate_group_rate=D/K`, `rows_in_duplicate_groups_rate=R_dup/N`, `excess_row_rate=E/N` with explicit names/denominators.
- [ ] When `N=0`/`K=0`, marked corresponding rates undefined; never defaulted to 100% pass.
- [ ] Separated duplicate-key detection from fuzzy entity matching and valid multi-version history.
- [ ] Inspected conflicting-payload groups, missing fingerprints, and retry/CDC metadata.
- [ ] Persisted `KEY_GROUP`-level outcomes and `ROW`-level evidence, keeping `row_refs` and appropriate access controls.
- [ ] Counted duplicate groups before any 1–n join; prevented row multiplication from joins or retries.
- [ ] Avoided `DISTINCT`, `DELETE`, or `MIN/MAX` to silently pick an unfounded survivor.
- [ ] Tracked `max_group_size`, size distribution, source/partition breakdowns, and backlog counts.
- [ ] Distinguished input data quality from post-dedup/quarantine quality.
- [ ] Preserved `FAIL` history, snapshots, rule versions, and remediation state; performed controlled reruns.

## Key Takeaways

**Measuring uniqueness** is not simply "counting duplicate rows." You must establish the **right key and grain**, separate **missing keys** from duplicate groups, and publish **duplicate groups (`D`)**, **rows in duplicate groups (`R_dup`)**, and **excess rows (`E`)** separately. The ratios **`D/K`**, **`R_dup/N`**, and **`E/N`** measure different facets; never apply one vague "duplicate rate" label to all of them. In **DATA_QUALITY**, PostgreSQL and Java automate measurement, while evidence, snapshots/versions, transparent denominators, and well-grounded handling policies distinguish replays, valid updates, and bad data without destroying business history.

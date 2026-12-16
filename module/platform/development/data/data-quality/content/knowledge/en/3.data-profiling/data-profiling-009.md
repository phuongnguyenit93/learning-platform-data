# Reconciling Profiles by Partition and Business Group

## Lesson Objectives

In the **DATA_QUALITY** module, data profiling does not merely list column types and table-wide `NULL` rates. To judge whether data is trustworthy, we must **reconcile quality profiles at the exact level where data is consumed**: a time partition, a business group (sales channel, region, transaction type, source system, etc.), and their intersection.

After completing this lesson in the **Data Profiling** chapter, learners will be able to:

1. Define the right **data grain**, partition key, and business group key before computing metrics.
2. Build profiles for each **partition × group**, tracking completeness, validity, accuracy, consistency, uniqueness, and timeliness.
3. Reconcile against prior partitions, comparable historical periods, peer groups, and source system manifests.
4. Detect completely missing groups/partitions, group-mix shifts, rising defect rates, and reconciliation deltas.
5. Write SQL to generate profiles, compare against baselines, and raise alerts; illustrate the decision step in Java.
6. Design traceable profiling outputs for pipeline monitoring and incident remediation.

## 1. Why Reconcile by Partition and Business Group?

Suppose an orders table has 11 rows on Dec 8 and 7 rows on Dec 9. Asking "why are there 4 fewer rows today?" does not pinpoint the cause. Splitting by **sales channel** reveals:

| Channel | Dec 8 | Dec 9 | Row change | Observation |
| --- | ---: | ---: | ---: | --- |
| WEB | 5 | 5 | 0% | Volume stable; inspect internal quality. |
| APP | 4 | 2 | -50% | Sharp drop; check real traffic and operational schedule. |
| STORE | 2 | **0** | -100% | Entire group's data may be lost. |
| **Total** | **11** | **7** | **-36.36%** | Overall total hides which group was impacted. |

Looking only at totals easily leads to the false conclusion that all groups dropped evenly. Conversely, if WEB still has 5 rows yet contains duplicate keys, negative amounts, and late arrivals, **stable volume does not mean good data**.

Distinguish three comparison axes:

- **Across time:** same WEB group across days/runs; compare with prior period or same weekday last week.
- **Across groups within a partition:** WEB, APP, STORE on the same day to catch mix shifts or missing groups.
- **Source to target:** row counts and value sums for the same group and window across source, staging, and curated layers to catch drops, duplicates, or faulty transforms.

A completely missing group **never appears in a `GROUP BY` output**. Therefore, reconciliation must join against an **expected partition and group matrix** derived from operational schedules, data contracts, or source manifests—never solely from groups currently present in the data.

## 2. Designing a Comparable Profile

### 2.1. Defining Keys and Measurement Time

In our order example, each raw row is **one record ingestion delivery**. Surrogate key `ingest_row_id` identifies the ingestion attempt, while `order_id` is the business key. An `order_id` appearing twice may be a retry or two valid CDC versions. This lab **assumes an order is received only once per partition/day and channel**; real CDC systems must adapt the rule to `(order_id, version)` or `event_id`.

We define:

- **Partition key:** `event_date = date(event_at, UTC)`, the transaction occurrence date rather than pipeline ingestion date.
- **Group key:** `sales_channel` with canonical values `WEB`, `APP`, `STORE`. Unrecognized values go into `UNKNOWN` for visibility instead of being dropped.
- **Profile cutoff time:** after the partition is considered complete per watermark/SLA; every comparison must record `as_of`.
- **Rule version:** consistent `rule_version` and metric definitions, because rule changes create artificial "quality shifts."
- **Record status:** revenue calculations include only paid, deduplicated transactions; raw profiling here counts **all statuses** to observe ingestion health.

> **Time zone note:** UTC is used here for reproducibility. If business days close in Vietnam time, use `(event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` consistently across partition computation, expectations, and baselines. Never mix UTC dates and local dates in comparisons.

Records missing `event_at` have no defined partition: inspect `event_at IS NULL` rows separately in raw or route them to an `UNASSIGNED_DATE` bucket in the profiler. Grouping only by valid dates can silently drop those rows from reports.

### 2.2. Metrics to Store per Partition × Group Key

| Metric | Calculation | Proper interpretation |
| --- | --- | --- |
| `raw_rows` | Total rows in group | Measures ingested volume; compare with manifest or baseline. |
| `missing_order_id_rows` | Rows missing order ID after trim | Field-level completeness; still check separately for missing entire groups. |
| `missing_amount_rows` | Rows with `amount IS NULL` | Denominator is `raw_rows` of **this group**. |
| `nonpositive_amount_rows` | Rows with `amount <= 0` | Illustrative validity metric; refunds follow separate business rules. |
| `distinct_order_ids` | Distinct non-empty order IDs | Not synonymous with valid transactions; grain must be defined. |
| `duplicate_excess_rows` | Rows with valid keys minus distinct keys | Excess rows under the one-key-per-group assumption. |
| `late_over_30m_rows` | Rows with `ingested_at - event_at > 30 minutes` | Measures late arrivals against illustrative SLA. |
| `positive_amount_sum` | Sum of positive raw amounts | For distribution observation; **do not use directly as revenue**. |
| `missing_amount_pct` | `missing_amount_rows / raw_rows × 100` | When `raw_rows = 0`, rate is **undefined**, not 0%. |

These metrics directly support completeness, validity, uniqueness, and timeliness. To evaluate **accuracy**, reconcile with an authoritative source such as a payment ledger. To evaluate **consistency**, check cross-table relationships, source/target alignment, or cross-group rules. Never infer accuracy or consistency just because row counts, `NULL` rates, and value domains look clean.

A profile can be keyed uniquely by:

`(dataset, partition_key, business_group, profile_version, as_of)`

Alongside metrics, store `source_system`, `run_id`, `watermark`, `rule_version`, and `record_count_expected` to trace back to the batch and initial expectations. Baselines are valid only under **matching semantics**, units, completion states, and record filters.

## 3. PostgreSQL Lab: Profiling Two Days

All SQL examples use **PostgreSQL** syntax; temporary tables live within **one session**. Sample data has 18 raw rows across Dec 8–9, 2026. Assume both days have closed and are ready for comparison.

### 3.1. Create Input Data

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    order_id      text,
    event_at      timestamptz,
    ingested_at   timestamptz,
    sales_channel text,
    amount_vnd    numeric(14, 2),
    status        text
);

INSERT INTO raw_orders
  (ingest_row_id, order_id, event_at, ingested_at,
   sales_channel, amount_vnd, status)
VALUES
  (1001, 'W001', '2026-12-08 08:00+00', '2026-12-08 08:05+00',
   'WEB',   100000, 'PAID'),
  (1002, 'W002', '2026-12-08 09:00+00', '2026-12-08 09:10+00',
   'WEB',   200000, 'PAID'),
  (1003, 'W003', '2026-12-08 10:00+00', '2026-12-08 10:08+00',
   'WEB',   150000, 'CANCELLED'),
  (1004, 'W004', '2026-12-08 11:00+00', '2026-12-08 11:04+00',
   'WEB',    50000, 'PAID'),
  (1005, 'W005', '2026-12-08 12:00+00', '2026-12-08 12:15+00',
   'WEB',   120000, 'PAID'),
  (1006, 'A001', '2026-12-08 08:30+00', '2026-12-08 08:40+00',
   'APP',    80000, 'PAID'),
  (1007, 'A002', '2026-12-08 09:40+00', '2026-12-08 09:45+00',
   'APP',    90000, 'PAID'),
  (1008, 'A003', '2026-12-08 10:30+00', '2026-12-08 10:35+00',
   'APP',    60000, 'NEW'),
  (1009, 'A004', '2026-12-08 12:10+00', '2026-12-08 12:12+00',
   'APP',   110000, 'PAID'),
  (1010, 'S001', '2026-12-08 10:00+00', '2026-12-08 10:03+00',
   'STORE',  50000, 'PAID'),
  (1011, 'S002', '2026-12-08 11:00+00', '2026-12-08 11:08+00',
   'STORE',  70000, 'PAID'),
  (1012, 'W006', '2026-12-09 08:00+00', '2026-12-09 08:02+00',
   'WEB',   100000, 'PAID'),
  (1013, 'W007', '2026-12-09 09:00+00', '2026-12-09 09:40+00',
   'WEB',   300000, 'PAID'),
  (1014, 'W007', '2026-12-09 09:00+00', '2026-12-09 09:41+00',
   'WEB',   300000, 'PAID'),
  (1015, 'W008', '2026-12-09 10:00+00', '2026-12-09 10:06+00',
   'WEB',     NULL, 'PAID'),
  (1016, 'W009', '2026-12-09 11:00+00', '2026-12-09 11:04+00',
   'WEB',    -1000, 'PAID'),
  (1017, 'A005', '2026-12-09 12:00+00', '2026-12-09 12:03+00',
   'APP',   140000, 'PAID'),
  (1018, 'A006', '2026-12-09 13:00+00', '2026-12-09 13:04+00',
   'APP',    70000, 'PAID');
~~~

Three seeded anomalies in Dec 9 data: WEB has `W007` appearing twice, one missing-amount row, and one negative-amount row; APP has reduced volume; STORE has zero records. Both `W007` rows arrived more than 30 minutes late.

### 3.2. Normalize Group Keys and Build Profile

Normalize group names before `GROUP BY` to avoid splitting groups due to whitespace or casing. Here we retain `UNKNOWN` to detect unexpected channel codes.

~~~sql
CREATE TEMP VIEW normalized_orders AS
SELECT
    ingest_row_id,
    order_id,
    (event_at AT TIME ZONE 'UTC')::date AS event_date,
    event_at,
    ingested_at,
    CASE
        WHEN UPPER(BTRIM(sales_channel)) IN ('WEB', 'APP', 'STORE')
            THEN UPPER(BTRIM(sales_channel))
        ELSE 'UNKNOWN'
    END AS channel,
    amount_vnd,
    status
FROM raw_orders;

CREATE TEMP VIEW profile_by_day_channel AS
SELECT
    event_date,
    channel,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd <= 0
    ) AS nonpositive_amount_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS distinct_order_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
    ) - COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS duplicate_excess_rows,
    COUNT(*) FILTER (
        WHERE ingested_at - event_at > INTERVAL '30 minutes'
    ) AS late_over_30m_rows,
    COALESCE(
        SUM(amount_vnd) FILTER (WHERE amount_vnd > 0), 0
    ) AS positive_amount_sum
FROM normalized_orders
GROUP BY event_date, channel;
~~~

**Mandatory side check:** the profile preserves `event_date IS NULL` as a separate group in PostgreSQL, yet subsequent JOINs against the expected calendar will **not match NULL**. Measure unassigned-date rows and route them to a separate check:

~~~sql
SELECT COUNT(*) AS unassigned_event_date_rows
FROM raw_orders
WHERE event_at IS NULL;

SELECT
    event_date,
    channel,
    raw_rows,
    missing_amount_rows,
    nonpositive_amount_rows,
    duplicate_excess_rows,
    late_over_30m_rows,
    ROUND(
        100.0 * missing_amount_rows / NULLIF(raw_rows, 0), 2
    ) AS missing_amount_pct
FROM profile_by_day_channel
ORDER BY event_date, channel;
~~~

Expected sample output:

| UTC Date | Group | Raw rows | Missing amount | Amount ≤ 0 | Excess duplicates | Late > 30 min |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Dec 8 | APP | 4 | 0 | 0 | 0 | 0 |
| Dec 8 | STORE | 2 | 0 | 0 | 0 | 0 |
| Dec 8 | WEB | 5 | 0 | 0 | 0 | 0 |
| Dec 9 | APP | 2 | 0 | 0 | 0 | 0 |
| Dec 9 | WEB | 5 | 1 | 1 | 1 | 2 |

**There is no row for Dec 9–STORE** in the `GROUP BY` output. That is precisely why we build an expected-group matrix next.

For WEB on Dec 9, missing-amount rate is **1/5 = 20%**, non-positive amount rate is **1/5 = 20%**, and late-arrival rate is **2/5 = 40%**. Excess duplicate rows equal **1**, distinct from **2 rows belonging to duplicated key `W007`**. To count all rows belonging to duplicated key groups, use `COUNT(*) OVER (PARTITION BY event_date, channel, order_id)` and count rows where `count > 1`.

`positive_amount_sum` for WEB on Dec 9 is **700,000 VND** because it includes two identical `W007` rows, while Dec 8 is **620,000 VND**, including a `CANCELLED` order. These are raw profiling sums, **never to be interpreted as valid revenue**.

## 4. Detecting Missing Groups/Partitions

### 4.1. Use an Expected Key List Instead of Observing Raw Alone

Assume per source contract that `WEB`, `APP`, and `STORE` all generate records each day in the illustrative period. We construct a two-day × three-channel matrix; in production, derive this from an **authoritative operational calendar, registry, or manifest** incorporating holiday and inactive-group exceptions.

~~~sql
CREATE TEMP TABLE expected_day_channel (
    event_date date NOT NULL,
    channel    text NOT NULL,
    PRIMARY KEY (event_date, channel)
);

INSERT INTO expected_day_channel (event_date, channel)
VALUES
  ('2026-12-08', 'WEB'),
  ('2026-12-08', 'APP'),
  ('2026-12-08', 'STORE'),
  ('2026-12-09', 'WEB'),
  ('2026-12-09', 'APP'),
  ('2026-12-09', 'STORE');

SELECT
    e.event_date,
    e.channel,
    COALESCE(p.raw_rows, 0) AS observed_rows,
    CASE
        WHEN p.event_date IS NULL THEN 'MISSING_GROUP'
        ELSE 'PRESENT'
    END AS group_presence,
    ROUND(
        100.0 * p.missing_amount_rows / NULLIF(p.raw_rows, 0), 2
    ) AS missing_amount_pct
FROM expected_day_channel AS e
LEFT JOIN profile_by_day_channel AS p
  ON p.event_date = e.event_date
 AND p.channel = e.channel
ORDER BY e.event_date, e.channel;
~~~

The output includes all **6 expected combinations**, showing **Dec 9–STORE = 0 rows, `group_presence = MISSING_GROUP`**. Its `missing_amount_pct` is `NULL`, meaning **a rate cannot be computed when there are zero rows**. Never output 0%, as that misleads readers into thinking a completely missing group has "zero defects."

To check for **undeclared groups** (e.g., `UNKNOWN`, `PARTNER`), anti-join in the reverse direction:

~~~sql
SELECT p.event_date, p.channel, p.raw_rows
FROM profile_by_day_channel AS p
LEFT JOIN expected_day_channel AS e
  ON e.event_date = p.event_date
 AND e.channel = p.channel
WHERE e.event_date IS NULL;
~~~

This query catches combinations present in data yet absent from the expected registry. On the current sample, it returns zero rows.

### 4.2. Distinguish "Missing Group" from "Valid Group with 0 Transactions"

STORE does not necessarily transact every day. If the operational calendar shows a store closed, `0` can be valid. Policies should distinguish:

- **EXPECTED_NONEMPTY:** group expected to contain at least one record; total absence is an error.
- **EXPECTED_MAY_BE_EMPTY:** valid group that may legitimately have zero transactions; requires a source heartbeat or manifest proving complete delivery.
- **NOT_EXPECTED:** group inactive for that day; appearing data indicates misgrouping or a new product requiring contract updates.

Stronger than calendar checks alone is a **manifest**: the source declares `partition_key`, `group_key`, record count, closing timestamp, and checksums. When the source declares STORE had 2 orders while the target has 0, you have proof of **missing data** rather than guessing from history.

## 5. Reconciling Profiles Against Baselines and Peer Groups

### 5.1. Comparing Counts Across Days

To include completely missing groups, compute `LAG` over the **LEFT JOINed expected matrix**, not solely over present profile rows.

~~~sql
WITH observed AS (
    SELECT
        e.event_date,
        e.channel,
        p.raw_rows,
        COALESCE(p.raw_rows, 0) AS observed_rows
    FROM expected_day_channel e
    LEFT JOIN profile_by_day_channel p
      ON p.event_date = e.event_date
     AND p.channel = e.channel
),
compared AS (
    SELECT
        *,
        LAG(observed_rows) OVER (
            PARTITION BY channel ORDER BY event_date
        ) AS previous_rows
    FROM observed
)
SELECT
    event_date,
    channel,
    observed_rows,
    previous_rows,
    ROUND(
        100.0 * (observed_rows - previous_rows)
              / NULLIF(previous_rows, 0), 2
    ) AS change_percent,
    CASE
        WHEN raw_rows IS NULL THEN 'MISSING_GROUP'
        WHEN previous_rows IS NULL THEN 'NO_BASELINE'
        WHEN previous_rows > 0
         AND observed_rows < previous_rows * 0.70 THEN 'VOLUME_DROP'
        ELSE 'OK'
    END AS volume_check
FROM compared
ORDER BY event_date, channel;
~~~

On Dec 9: **APP dropped 50%**, triggering `VOLUME_DROP`; **STORE is absent**, triggering `MISSING_GROUP`; **WEB still has 5 rows**, so volume alone shows `OK` even though its internal quality degraded. The **>30% drop** threshold is illustrative. For tiny groups of 2–4 rows, a 1–2 row shift causes huge percentage swings; production systems need absolute volume floors and confidence checks rather than inferring causes from percentages alone.

A **sound baseline** accounts for arrival cutoff, day of week, holidays, promotions, seasonality, and operating hours. Comparing Monday against Sunday easily produces false alerts. For streaming data, compare only partitions past **watermark + grace period**; in-flight partitions yield provisional profiles subject to recomputation.

### 5.2. Compare Rates Rather Than Raw Counts Alone

Group sizes vary, so raw error counts are not directly comparable. If WEB has 10 defects out of 10,000 rows while APP has 3 defects out of 5 rows, APP needs priority despite its smaller absolute count.

Example query displaying valid rates:

~~~sql
SELECT
    event_date,
    channel,
    raw_rows,
    ROUND(100.0 * missing_amount_rows / NULLIF(raw_rows, 0), 2)
        AS missing_amount_pct,
    ROUND(100.0 * nonpositive_amount_rows / NULLIF(raw_rows, 0), 2)
        AS nonpositive_amount_pct,
    ROUND(100.0 * late_over_30m_rows / NULLIF(raw_rows, 0), 2)
        AS late_over_30m_pct,
    ROUND(100.0 * duplicate_excess_rows / NULLIF(raw_rows, 0), 2)
        AS duplicate_excess_pct
FROM profile_by_day_channel
ORDER BY event_date, channel;
~~~

**Important denominator and interpretation notes:**

- `duplicate_excess_pct` measures **excess duplicate rows by key**, not the share of all rows belonging to duplicate-key groups.
- One row can violate multiple rules; never sum rule error rates to claim a "total defective row rate."
- Per-channel rates must use the **same record population and filter rules**. When computing overall quality, sum **numerators and denominators** before dividing; averaging percentages across differently sized groups introduces distortion.
- When group mix shifts, table-wide quality can appear to improve even while every individual group worsens, or vice versa. Inspect both **per-group rates** and **group share of total volume** (related to Simpson's paradox).

Daily group share can be computed as:

~~~sql
SELECT
    event_date,
    channel,
    raw_rows,
    ROUND(
        100.0 * raw_rows
              / NULLIF(SUM(raw_rows) OVER (PARTITION BY event_date), 0), 2
    ) AS share_of_day_percent
FROM profile_by_day_channel
WHERE event_date IS NOT NULL
ORDER BY event_date, channel;
~~~

The result reflects share across **received groups only**. If a group disappears completely, it vanishes here; pair with the Section 4 expected matrix so missing data is never hidden.

### 5.3. Reconciling Against Source System Manifests

History highlights changes, not whether a change is a defect. With trusted source counts, reconcile on matching `event_date` and `channel`:

~~~sql
WITH source_manifest(event_date, channel, source_orders) AS (
    VALUES
      (DATE '2026-12-09', 'WEB',   4::bigint),
      (DATE '2026-12-09', 'APP',   2::bigint),
      (DATE '2026-12-09', 'STORE', 2::bigint)
)
SELECT
    m.event_date,
    m.channel,
    m.source_orders,
    COALESCE(p.raw_rows, 0) AS received_raw_rows,
    COALESCE(p.distinct_order_ids, 0) AS distinct_order_ids,
    COALESCE(p.raw_rows, 0) - m.source_orders AS raw_row_delta,
    COALESCE(p.distinct_order_ids, 0) - m.source_orders
        AS distinct_order_delta
FROM source_manifest m
LEFT JOIN profile_by_day_channel p
  ON p.event_date = m.event_date
 AND p.channel = m.channel
ORDER BY m.channel;
~~~

Assuming `source_orders` in the manifest is **unique orders by business key**, we obtain:

| Dec 9 | Source declared | Target raw rows | Distinct order IDs | Raw delta | Distinct delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| APP | 2 | 2 | 2 | 0 | 0 |
| STORE | 2 | 0 | 0 | -2 | -2 |
| WEB | 4 | 5 | 4 | +1 | 0 |

WEB has one extra delivery, while STORE lost two orders compared to source. Matching WEB distinct key counts **does not prove** amounts and statuses are accurate. Accuracy reconciliation must add settled amounts from the payment ledger, point-in-time statuses, reconciliation keys, and symmetric anti-joins (`FULL OUTER JOIN` or `LEFT JOIN`) to find keys present on only one side.

In CDC systems, event rows can exceed current orders; never compare source events directly against target entity keys. Declare explicitly whether the manifest counts **events**, **changes**, or **business entities** before taking deltas.

## 6. Generating Quality Decisions and Alerts in Java

SQL computes profile metrics; Java can read those summary rows and decide **PASS / WARN / BLOCK** per contract. The standalone **Java 17+** example below simulates comparing two profiles:

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class ProfileComparison {
    record Profile(
        LocalDate day,
        String channel,
        long rows,
        long missingAmount,
        long nonPositiveAmount,
        long duplicateExcess,
        long lateRows
    ) {}

    record Finding(String code, String message, String severity) {}

    static List<Finding> compare(
            Profile previous,
            Profile current,
            boolean expectedNonEmpty) {
        List<Finding> findings = new ArrayList<>();

        if (current == null) {
            if (expectedNonEmpty) {
                findings.add(new Finding(
                    "MISSING_GROUP", "Entire expected group missing", "BLOCK"));
            }
            return findings;
        }

        if (previous != null && previous.rows() > 0
                && current.rows() < previous.rows() * 0.70) {
            findings.add(new Finding(
                "VOLUME_DROP", "Row count dropped over 30%", "WARN"));
        }
        if (current.missingAmount() > 0
                || current.nonPositiveAmount() > 0) {
            findings.add(new Finding(
                "AMOUNT_QUALITY", "Missing or invalid amount domain", "BLOCK"));
        }
        if (current.duplicateExcess() > 0) {
            findings.add(new Finding(
                "DUPLICATE_ORDERS", "Excess rows for order key", "BLOCK"));
        }
        if (current.lateRows() > 0) {
            findings.add(new Finding(
                "LATE_ARRIVAL", "Late-arriving events detected", "WARN"));
        }
        return List.copyOf(findings);
    }

    public static void main(String[] args) {
        LocalDate previousDay = LocalDate.parse("2026-12-08");
        LocalDate currentDay  = LocalDate.parse("2026-12-09");

        Profile oldWeb = new Profile(
            previousDay, "WEB", 5, 0, 0, 0, 0);
        Profile newWeb = new Profile(
            currentDay, "WEB", 5, 1, 1, 1, 2);

        Profile oldApp = new Profile(
            previousDay, "APP", 4, 0, 0, 0, 0);
        Profile newApp = new Profile(
            currentDay, "APP", 2, 0, 0, 0, 0);

        Profile oldStore = new Profile(
            previousDay, "STORE", 2, 0, 0, 0, 0);

        System.out.println("WEB:   " + compare(oldWeb, newWeb, true));
        System.out.println("APP:   " + compare(oldApp, newApp, true));
        System.out.println("STORE: " + compare(oldStore, null, true));
    }
}
~~~

Illustrative outcome: **WEB has BLOCK-level amount and duplicate-key errors plus a late-arrival warning; APP has a volume-drop warning; STORE is BLOCKed because an expected group has no data**.

This Java example intentionally evaluates one normalized group; production code must also verify that `day/channel` align between profile and baseline, `profile_version` matches, `as_of/watermark` is ready, minimum volume guards prevent noisy alerts, and operational calendar exceptions apply. Overall batch status should take the highest severity across **required** groups while retaining every `Finding` for investigation.

**Never compare an unclosed day with a closed day.** If a group currently has 0 records because the pipeline is mid-run, the initial status is `PENDING/INCOMPLETE`; only after the SLA deadline and manifest check should an actionable `MISSING_GROUP` be raised.

## 7. Remediation and Ongoing Monitoring of Reconciliation Results

When profiles shift, operators must answer: **where did it change, since when, which data is impacted, and what recovers it?**

Typical remediation flow:

1. **Scope:** from `dataset + event_date + channel`, identify source manifest, batch/run, physical partition, affected keys, and downstream reports.
2. **Classify:** missing group; volume drop; rising error rate; duplicate keys; late arrivals; potentially valid distribution shift. Check operating schedules and watermarks before flagging errors.
3. **Source reconciliation:** compare counts at the same grain, missing/extra key sets, totals by currency and status; separate source bugs, ingestion bugs, and transform bugs.
4. **Preserve evidence:** save before/after profiles, rule versions, redacted samples, and error record IDs. Quarantine only records needing remediation; retain raw data per retention policy.
5. **Fix source or recover pipeline:** repair channel/schema mapping, replay lost events, or enforce idempotent retry handling by event key/version.
6. **Re-profile:** after backfill, rerun identical measurements on impacted partitions/groups and reconcile against the manifest. Resync downstream consumers if bad data was consumed.
7. **Close incident with evidence:** log owner, root cause, fix timestamp, before/after deltas, and preventive controls.

In our sample data, investigate why APP dropped 4 → 2, recover/reconcile the two missing STORE orders, and inspect `W007` retries. WEB rows with missing/negative amounts must be quarantined or blocked from trusted datasets before financial aggregation. For late events, check whether aggregation windows have already closed to decide on recomputation.

### Long-Term Operational Metrics

| Scope | Metric/label | Purpose |
| --- | --- | --- |
| Per `dataset/partition/group` | `raw_rows`, `expected_rows`, `missing_group`, `freshness_minutes` | Know whether partitions/groups arrived completely and on time. |
| Per `dataset/partition/group/rule` | `violation_rows`, `violation_rate`, `severity` | Identify which rules and groups are degrading. |
| Per comparison | `baseline_period`, `delta_count`, `delta_pct`, `profile_version` | Investigate causes of shifts. |
| Per run | `run_id`, `watermark`, `status`, `checked_at` | Diagnose, replay, and track recovery. |

Never embed `order_id`, customer IDs, or payloads into time-series metric labels; label cardinality will explode and leak sensitive data. Record-level details belong in access-controlled error/quarantine stores. Alerts should name partition, group, rule, severity, and run link so responders can act immediately.

### Mistakes to Avoid

- **Comparing only overall profiles:** misses small groups that vanished completely or channel-specific defects.
- **Using `INNER JOIN` to compare groups:** groups present on only one side disappear. Use `LEFT JOIN` from the expected list or `FULL OUTER JOIN` to see both sides.
- **Reporting 0% for empty groups:** wrong denominator; represent missing groups and undefined rates separately.
- **Comparing counts across different grains:** events vs. entities, raw vs. curated, or ingest-day partitions vs. event-day partitions.
- **Comparing incomplete partitions:** fluctuations may simply reflect unfinished processing; respect watermarks/SLAs.
- **Ignoring rule and group-catalog changes:** metrics are incomparable if versions or channel mappings changed.
- **Relying solely on percentage thresholds:** small groups swing wildly; use absolute floors, history, and business context.
- **Equating matching row counts with accuracy:** still reconcile values, missing/extra keys, and authoritative sources.

## 8. Practice Exercises

Using the SQL from Sections 3–5:

1. **Read the profile:** verify the total of 18 rows; list row counts across the five `event_date × channel` combinations present. Explain why the expected matrix has six combinations.
2. **Measure shifts:** identify the group with >30% row-count change; interpret the 0-row group and the group whose row count stayed flat while quality degraded.
3. **Compare rates:** compute `missing_amount_pct`, `nonpositive_amount_pct`, and `late_over_30m_pct` for WEB on Dec 9. Explain why you cannot sum them into a total defective-row rate.
4. **Reconcile with manifest:** run the query in Section 5.3; identify which group has excess deliveries and which lacks orders. Propose an anti-join query to list missing keys when a source key table is available.
5. **Add a grouping dimension:** add `status` to the profile key to compare WEB–PAID and WEB–CANCELLED. How must the expected-group table change so zero `CANCELLED` transactions are not falsely flagged as errors?
6. **Switch business date:** change partitioning from UTC to `Asia/Ho_Chi_Minh` and list synchronization requirements for manifests, watermarks, and baselines.
7. **Incident response:** outline handling when STORE loses two orders, WEB has duplicate keys, a negative amount, and late events; state conditions required before republishing data.

**Quick-check answers:** Dec 8 has 11 rows (WEB 5, APP 4, STORE 2); Dec 9 has 7 rows (WEB 5, APP 2, STORE 0). APP dropped **50%**; STORE is **MISSING_GROUP** against the contract; WEB on Dec 9 has **20% missing amount, 20% non-positive amount, 40% late**, and 1 excess duplicate row despite unchanged total rows. The Dec 9 manifest shows WEB has **1 extra raw row** and STORE is missing **2 order IDs**.

## Key Takeaways

**Data profiling reconciliation must operate at the same grain, partitioning scheme, group definitions, and completion state.** Place observed groups alongside **expected groups**, compare each group against an appropriate baseline, and reconcile target data against authoritative sources. That catches **vanished groups**, **volume shifts**, **rising defect rates**, and **business discrepancies**—issues that format checks or table-wide summary profiles fail to uncover fully.

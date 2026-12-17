# Avoiding Row Multiplication from Non-Unique Join Keys

## 1. Objective: Join the Right Data Before Trusting Computed Results

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible data sources; and use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. In the **Data Joining and Calculations** chapter, this lesson focuses on an easily overlooked defect: **joining data on a non-unique key causes a record to appear multiple times, corrupting subsequent row counts, sums, and ratios**.

Suppose a Table panel has Query A returning total HTTP responses by `(service, region)` and Query B returning 5xx counts by `(service, status_code)`. Both share a `service` field. If joined **solely on `service`**, a traffic row can combine with multiple error rows, and an error row can appear across multiple regions. The table still looks plausible: complete columns, numbers, even red–green thresholds. Yet total requests, 5xx counts, and the error ratio **no longer represent reality**.

After this lesson, you will be able to:

1. Identify the **data granularity (grain)** and **join key** of each query before adding transformations.
2. Distinguish **one-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:M)** relationships; explain arithmetically why joins can **multiply rows (fanout)**.
3. Spot non-unique keys caused by **missing region, environment, instance, status, time bucket, or request ID**, or by duplicate records in metadata.
4. Use **SQL pre-aggregation**, **composite keys**, uniqueness checks, and `sum(numerator)/sum(denominator)` to prevent double-counting.
5. Use Grafana **Join by field**, **Merge**, **Group by**, **Reduce**, and **Labels to fields** deliberately; inspect outputs in **Transformations preview, Panel Inspect, and Explore**.
6. Understand the difference between table joins in Grafana and **vector matching** in PromQL; never use `group_left` as a trick to mask cardinality bugs.
7. Design tests for **row counts, duplicate keys, null values, time scope, and control totals** before saving or provisioning dashboards.

> **Version note:** `Join by field` mode names such as **INNER**, **OUTER (TIME SERIES)**, and **OUTER (TABULAR)**, along with behavior across multiple frames and repeated keys, may vary by Grafana version. The 2×3 counts below are deterministic results of **relational SQL join semantics**; for Grafana transformations, **observe the actual output** rather than assuming it replicates every SQL case identically.

## 2. Data Granularity Must Be Defined Before Joining

**Grain** answers the question: **“What single unit does one row or one series represent?”** Examples:

| Source | One Row or One Series Represents | Candidate Key for Goal |
| --- | --- | --- |
| Raw HTTP response events | One completed HTTP response | `request_id` or a reliable event key set if truly unique |
| Traffic aggregate | Total responses for a service in a region over 15 minutes | `(environment, service, region, window_start)` |
| Error aggregate | HTTP 5xx count for a service, region, status code over 15 minutes | `(environment, service, region, status_code, window_start)` |
| Service metadata | One current service | `(environment, service)` **if** the catalog genuinely guarantees uniqueness |
| Deployment metadata | One deployment of a service | `(environment, service, deployment_id)` |
| Pod metrics | One metric for a pod/instance over time | `(cluster, namespace, pod, metric, timestamp)` or full matching labels |
| Loki log entries | One log line or one event depending on instrumentation | Timestamp + stream labels **are not necessarily a unique event key** |
| Tempo spans | One span within a trace | Trace ID + span ID; not automatically an HTTP request |
| Post-transformation Grafana Table | Rows per chosen query/transformation structure | Must re-verify; never infer solely from column names |

A query using `GROUP BY service, region` has a different grain from one using `GROUP BY service`. **Sharing a `service` field does not mean two queries share the same grain.**

A very effective self-check is writing above each query:

```text
Query A: 1 row / (environment, service, region, 15-minute bucket)
Query B: 1 row / (environment, service, status_code, 15-minute bucket)
Wanted output: 1 row / (environment, service, region, 15-minute bucket)
```

From these three lines, you immediately see **Query B does not match the desired output grain**, and joining on `service` cannot reliably attribute 5xx errors to each region.

## 3. Unique vs. Non-Unique Join Keys: 1:1, 1:N, and N:M Relationships

### 3.1. One-to-One (1:1)

If Query A has exactly one row `(prod, checkout)` and Query B also has exactly one row `(prod, checkout)`, joining on `(environment, service)` is **1:1**. One matched row yields one output row. This is the cleanest form for placing `requests` and `errors_5xx` into the same Table.

### 3.2. One-to-Many (1:N)

If Query A has **one service row** while Query B has **three region rows** for that service, one row from A can repeat across three rows after joining. That **can be completely valid** if the goal is attaching service-level metadata to each region, yet if you recompute total `requests` by summing those three rows, you **triple the service total**.

For example, a service has `10,000 requests` and three regions. Attaching `10,000` to every region causes `SUM(requests)` over the joined table to return `30,000`, not 10,000. This is **fanout**, even though every row accurately reflects the service relationship.

### 3.3. Many-to-Many (N:M)

If A has **two rows** with the same join key and B has **three rows** with that key, a **SQL join** on that key produces **2 × 3 = 6 rows** when all match. Each A row repeats three times, and each B row repeats twice.

```mermaid
flowchart LR
    A["Query A: 2 rows same service"] --> J["Join only on service"]
    B["Query B: 3 rows same service"] --> J
    J --> C["SQL: 2 × 3 = 6 rows"]
    C --> D["SUM(requests), SUM(errors) get multiplied"]
    D --> E["Ratios and Top N can be wrong"]
    E --> F["Fix: same grain + unique key"]
```

**Important distinction:** N:M joins are not always wrong; for instance, an official report of all product–promotion pairs may require combinations. However, when the goal is **one row per service/region with non-duplicated metrics**, an N:M join is a signal to stop and inspect.

## 4. Running Example: Traffic by Region, 5xx by Status Code

Suppose we have data over **15 minutes**, environment `prod`, service `checkout`:

**Query A — Total HTTP responses by region**

| environment | service | region | requests |
| --- | --- | --- | ---: |
| prod | checkout | ap | 8,000 |
| prod | checkout | eu | 2,000 |
| **Total** | | | **10,000** |

**Query B — Total HTTP 5xx by status code, already summed across all regions**

| environment | service | status_code | errors_5xx |
| --- | --- | ---: | ---: |
| prod | checkout | 500 | 30 |
| prod | checkout | 502 | 50 |
| prod | checkout | 503 | 20 |
| **Total** | | | **100** |

Both A and B contain `environment` and `service`, yet **A groups by `region`**, while B groups by `status_code`. **No key indicates which error occurred in which region.**

### 4.1. Wrong Join on Service Creates Fanout

With SQL or a join having equivalent semantics:

```sql
SELECT
  a.region,
  a.requests,
  b.status_code,
  b.errors_5xx
FROM requests_by_region AS a
JOIN errors_by_status AS b
  ON a.environment = b.environment
 AND a.service = b.service;
```

**Six output rows**:

| region | requests | status_code | errors_5xx |
| --- | ---: | ---: | ---: |
| ap | 8,000 | 500 | 30 |
| ap | 8,000 | 502 | 50 |
| ap | 8,000 | 503 | 20 |
| eu | 2,000 | 500 | 30 |
| eu | 2,000 | 502 | 50 |
| eu | 2,000 | 503 | 20 |

Running `SUM(requests)` yields **30,000**, triple the real figure; `SUM(errors_5xx)` yields **200**, double the real figure. **Wrong ratio** if computed from those multiplied sums:

```text
From wrong joined table: 100 × 200 / 30000 ≈ 0.67%
From raw source data:    100 × 100 / 10000 = 1.00%
```

Here the wrong ratio is **lower than reality**—fanout does not always skew numerator and denominator in the same direction. When row multiplication differs between numerator and denominator, `errors/requests` can be inflated, deflated, or coincidentally match the true value. **A plausible-looking ratio does not prove a join is safe.**

### 4.2. A Simpler Mistake: Attaching Total 5xx to Each Region

Suppose Query B is aggregated into **one checkout row with 100 errors**, while A still has two region rows. Joining on service returns:

| region | requests | errors_5xx |
| --- | ---: | ---: |
| ap | 8,000 | 100 |
| eu | 2,000 | 100 |

Someone might misread this as:
- `ap`: 100/8,000 = 1.25%.
- `eu`: 100/2,000 = 5.00%.
- Post-join total: 200 errors.

**Neither regional ratio has any basis**, because B was never broken down by region. You must **re-query errors with the region label** or change the goal to the service level—never “split” 5xx counts by guesswork.

## 5. Desired Output: One Row by Service and Region

Suppose the raw source data actually allows identifying the region of each 5xx. Query B at the proper region grain shows:

| environment | service | region | errors_5xx |
| --- | --- | --- | ---: |
| prod | checkout | ap | 40 |
| prod | checkout | eu | 60 |
| **Total** | | | **100** |

Now A and B share the exact same grain: **one row per `(environment, service, region, 15m)`**. Correct result:

| region | requests | errors_5xx | error_rate_pct |
| --- | ---: | ---: | ---: |
| ap | 8,000 | 40 | 0.5% |
| eu | 2,000 | 60 | 3.0% |
| **Total** | **10,000** | **100** | **1.0%** |

The overall ratio must be calculated from **sum of numerators / sum of denominators**:

```text
error_rate_pct(region) = 100 × errors_5xx(region) / requests(region)

ap:     100 × 40 / 8000  = 0.5%
eu:     100 × 60 / 2000  = 3.0%
global: 100 × (40+60) / (8000+2000) = 1.0%
```

**Do not take a simple unweighted mean** `(0.5% + 3.0%)/2 = 1.75%` to represent all of checkout. The two regions carry different traffic; proper aggregation weights by total responses. Even after a valid join, **post-join aggregation still requires valid statistical semantics**.

## 6. Three Conditions to Document Before Clicking Join by Field

For each A/B source pair, write down:

1. **Output grain:** do you want **one row per service**, **service + region**, **service + pod**, or **service + time bucket**?
2. **Uniqueness contract:** which field set must be **unique in each source prior to joining**? For example, both A and B unique by `(environment, service, region, window_start)`.
3. **Join semantics:** when one side **has no row**, should the output keep or drop it? When one side has **multiple rows**, is the join intentional? What happens to `null` and unmatched rows?

A small checklist table:

| Check | A — requests | B — 5xx | Decision |
| --- | --- | --- | --- |
| Grain | service+region+window | service+region+status+window | **Cannot join directly yet** |
| Intended key | env+service+region+window | env+service+region+window | B must aggregate status first |
| 1 row per key? | Yes after aggregation | Yes after aggregation | Ready to join |
| Same time window? | 15m, same boundaries | 15m, same boundaries | Valid to compare |
| Same traffic set? | All HTTP responses | Only 5xx responses of that set | Numerator is subset of denominator |
| What does missing B mean? | N/A | Missing data or confirmed 0 errors? | Must distinguish |
| Expected output | 2 rows | 2 rows | **2 rows**, not 4 or 6 |

If any line cannot be answered, **pause calculation design** and inspect the data source first. Sometimes displaying two separate sources in a Table preserves meaning better than forcing a join.

## 7. Joining with Composite Keys: Environment, Service, Region, and Time

Real-world data usually spans **multiple environments, clusters, regions, and time intervals**. A `service`-only key is far too weak.

### 7.1. Why Environment Matters

Suppose you have:
- `prod / checkout / ap`, 8,000 requests.
- `staging / checkout / ap`, 100 requests.
- B only has `checkout / ap`, 40 errors from prod.

Joining without `environment` can attach **40 prod errors** onto the staging row as well, making staging appear to have a 40% error rate. **Identical service names do not make two rows the same entity.**

### 7.2. Same Region but Different Clusters

A service runs on two clusters in the same region. If Query A breaks down by `(cluster, service, region)` while B only has `(service, region)`, B's errors can multiply across both clusters. Decide:
- **Want one row per region?** Aggregate both sources up to region.
- **Want one row per cluster?** B must carry cluster from the measurement source; never infer cluster from region.

### 7.3. With Time Buckets, the Join Key Must Include Aligned Time

Two queries share service+region, with multiple per-minute rows. Joining solely on service+region allows **each minute in A to pair with every minute in B**. The key needs an aligned `window_start`/`time` representing the exact same interval semantics.

**Grafana note:** `Join by field` in typical versions lets you pick **one field** directly as the key. When a **composite key** is needed, prefer joining in SQL or a data source supporting multi-condition joins; if forced to construct a composite key field for display, **design an unambiguous encoding** and check nulls and delimiters. Never concatenate strings carelessly as `service + region` because `("ab","c")` and `("a","bc")` both yield `"abc"`.

## 8. SQL: Sometimes the Safest Way Is Not to Join at All

If the source data is **a single HTTP response events table** containing status, environment, and region for every response, compute `requests` and `errors_5xx` in **one `GROUP BY`**, avoiding any join between two separate results.

Assume PostgreSQL has table:

```text
http_response_events(
  response_time timestamptz,
  environment text,
  service text,
  region text,
  request_id text,
  status_code integer
)
```

Each row is assumed to be **one completed response without duplicate writes**. Example SQL for Grafana:

```sql
SELECT
  environment,
  service,
  region,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct
FROM http_response_events
WHERE $__timeFilter(response_time)
  AND environment = 'prod'
  AND service = 'checkout'
GROUP BY environment, service, region
ORDER BY errors_5xx DESC, region ASC;
```

**Why is this safer than joining two tables?**

- Numerator and denominator come from the **exact same response set** within the same time range.
- `GROUP BY` yields one row per `(environment, service, region)`.
- There is no second source with multiple rows per key multiplying traffic.
- `NULLIF(COUNT(*),0)` guards against zero denominator, even though any materialized group has `COUNT(*) > 0`.
- `ORDER BY` sorts properly aggregated data rather than rankings distorted by multiplied rows.

**Limitation:** if the source logs **one record at the gateway and another at checkout** for what you define as the same request, `COUNT(*)` can still double-count. In that case, you need a unique event grain/ID or a justified deduplication step. Do not treat `COUNT(DISTINCT request_id)` as a universal cure for duplicate data if request IDs can be absent, reused, or altered across retries.

## 9. SQL: Pre-Aggregate Two Sources to the Same Grain Before Joining

Total requests and total 5xx errors do not always live in the same table. When A and B are **separate rollup tables**, normalize each side's grain before joining.

Assumptions:
- `request_buckets(environment, service, region, window_start, requests)` may contain multiple shards/instances per key tuple.
- `error_buckets(environment, service, region, status_code, window_start, errors_5xx)` has multiple 5xx codes and shards.
- `window_start` is generated with identical bucket boundaries and timezone.

PostgreSQL example:

```sql
WITH traffic AS (
  SELECT
    environment, service, region, window_start,
    SUM(requests) AS requests
  FROM request_buckets
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY environment, service, region, window_start
),
errors AS (
  SELECT
    environment, service, region, window_start,
    SUM(errors_5xx) AS errors_5xx
  FROM error_buckets
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
    AND status_code BETWEEN 500 AND 599
  GROUP BY environment, service, region, window_start
)
SELECT
  a.window_start AS "time",
  a.environment,
  a.service,
  a.region,
  a.requests,
  b.errors_5xx,
  CASE
    WHEN a.requests > 0 AND b.errors_5xx IS NOT NULL
    THEN ROUND(100.0 * b.errors_5xx / a.requests, 2)
    ELSE NULL
  END AS error_rate_pct
FROM traffic AS a
LEFT JOIN errors AS b
  ON a.environment = b.environment
 AND a.service = b.service
 AND a.region = b.region
 AND a.window_start = b.window_start
ORDER BY a.window_start, a.service, a.region;
```

After `GROUP BY`, both CTEs `traffic` and `errors` contain **at most one row per composite key** (assuming comparable non-null key fields). `LEFT JOIN` retains traffic rows when no matching error row exists, surfacing `errors_5xx = NULL` instead of dropping the group from the table.

**Do not blindly use `COALESCE(b.errors_5xx, 0)` in all cases.** An absent `errors` row may mean **no errors** if the pipeline guarantees complete generation and missing rows are formally defined; yet it can also mean **lost data, mismatched filters, or slow ingestion**. Before zero-filling the numerator, know the data contract and monitor telemetry completeness.

### 9.1. Why Same Window and Boundaries Matter

If A uses 5-minute buckets starting `14:00`, `14:05` while B uses buckets starting `14:02`, `14:07`, exact-timestamp joins **will not match**. Broadening the join to “same hour” creates an **N:M** explosion across multiple buckets within that hour.

**Right approach:** standardize bucket boundaries in queries or storage and use matching statistical intervals, instead of stripping time from the join key just to “get some output.”

### 9.2. Watch Out for Nulls in Composite Keys

In SQL, `NULL = NULL` does not evaluate to TRUE. If `region` is null on some rows, `a.region = b.region` **will not match two null rows** together. Classify `UNKNOWN_REGION` or apply an explicit null-handling policy; never collapse all null regions into a single region and sum unrelated data.

## 10. SQL: Verify Uniqueness Before Joining

A key is safe only when it is **appropriately unique for the target grain**. There are two types of checks:

- **Source data contract:** does a dimension table, `region_centroids`, have one row per `region_id`?
- **Post-aggregation contract:** do Query A and Query B after `GROUP BY` have one row per `(environment, service, region, window_start)`?

### 10.1. Finding Duplicate Keys in a Table Expected to Be Unique

Assume `service_region_metadata` is designed to hold **one row per `(environment, service, region)`**:

```sql
SELECT
  environment,
  service,
  region,
  COUNT(*) AS copies
FROM service_region_metadata
GROUP BY environment, service, region
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

If this query returns rows, **the metadata violates its uniqueness contract**. Joining 10 traffic rows against a dimension containing two copies for the same key can double traffic in the output.

**Note:** a raw event table **intentionally** contains multiple rows sharing `service/region`. Running this check on raw events and calling them “duplicates” is wrong. First confirm what grain the table is **expected** to have.

### 10.2. Checking Uniqueness of Two Aggregated Results

For snapshot tables or saved query outputs, use the diagnostic pattern:

```sql
SELECT
  environment, service, region, window_start,
  COUNT(*) AS rows_per_key
FROM request_aggregate_snapshot
GROUP BY environment, service, region, window_start
HAVING COUNT(*) > 1;
```

Run the equivalent on the errors table already **aggregated across `status_code`**. If the result is non-empty, 1:1 uniqueness on the target key has not been achieved. In PostgreSQL, you can add an appropriate **UNIQUE constraint/index** on tables meant to enforce uniqueness, after cleaning bad data and defining null behavior. Never add UNIQUE constraints to raw event tables that legitimately store multiple rows.

### 10.3. Comparing Sums Before and After Joining

Record three pairs of figures:

```text
A rows before join
B rows before join
Joined rows after join

SUM(A.requests) before join
SUM(A.requests) after join
SUM(B.errors_5xx) before join
SUM(B.errors_5xx) after join
```

In Section 4's example, A had 2 rows, B had 3 rows, and the bad join returned 6 rows. `SUM(requests)` jumped from **10,000 to 30,000** and `SUM(errors_5xx)` from **100 to 200**. This is an immediately verifiable fanout signal.

**Limitation:** matching totals **are not sufficient** to prove a join is accurate: one dropped row and one doubled row can cancel out in the sum. Also inspect **rows per key**, unmatched keys, and key-group reconciliations.

## 11. Simple SQL Tests to Detect Fanout

### 11.1. Count Rows per Key on Both Sides

Assume tables `a_result` and `b_result` are materialized outputs of queries A/B in a lab:

```sql
SELECT
  'A' AS side,
  environment,
  service,
  COUNT(*) AS rows_per_service
FROM a_result
GROUP BY environment, service
UNION ALL
SELECT
  'B' AS side,
  environment,
  service,
  COUNT(*) AS rows_per_service
FROM b_result
GROUP BY environment, service
ORDER BY environment, service, side;
```

In the checkout example, this returns **A=2**, **B=3** for `(environment, service)`. That does not prove the data source has unintended duplicates; it proves **the intended join key is not unique** on either side.

### 11.2. Calculate Expected Fanout per Key

```sql
WITH a_counts AS (
  SELECT environment, service, COUNT(*) AS n_a
  FROM a_result
  GROUP BY environment, service
),
b_counts AS (
  SELECT environment, service, COUNT(*) AS n_b
  FROM b_result
  GROUP BY environment, service
)
SELECT
  a.environment,
  a.service,
  a.n_a,
  b.n_b,
  a.n_a * b.n_b AS expected_inner_join_rows
FROM a_counts AS a
JOIN b_counts AS b
  ON a.environment = b.environment
 AND a.service = b.service
ORDER BY expected_inner_join_rows DESC;
```

In a **SQL inner join** on these two columns, each key produces `n_a × n_b` rows. If you intended **one row per service**, any `n_a > 1` or `n_b > 1` requires revisiting the grain. If **multiple rows are intentional**, define post-join totals so service-level figures are never summed repeatedly.

### 11.3. Find Unmatched Rows

An `INNER JOIN` can shrink row counts by dropping keys present only in A or B. A `LEFT JOIN` keeps A while placing `NULL` where B lacks a match. In practice, count **unmatched keys** and identify whether they stem from missing telemetry, differing scope, differing labels, or offset timestamps.

Never use `INNER JOIN` as a way to “eliminate errors” when missing data is itself a signal requiring investigation.

## 12. Grafana Join by Field: Inspect Actual Output Instead of Trusting Transformation Names

In **panel editor → Transformations**, `Join by field` merges frames on a shared field. Some versions provide modes such as:

- **INNER:** keeps only records with matching keys per the implementation's semantics.
- **OUTER (TIME SERIES):** helpful for retaining timestamps that do not appear simultaneously across series, though alignment/gaps must be understood.
- **OUTER (TABULAR):** helpful for retaining table rows even when counterparts are missing in some frames, depending on version.

**Do not assume** every mode obeys exact SQL rules when encountering **duplicate keys, differing frame structures, or repeated timestamps**. You must **inspect actual output row counts and field values** before applying Reduce/Group by to produce totals.

### 12.1. Safe Workflow Before Join by Field

1. Open Query A and B separately in **Explore** if the data source permits; check labels and time ranges of each query.
2. In the panel editor, inspect **Transformations** and pre-join data: frame count, fields, types, row counts, and grain of A/B.
3. Explicitly write down the **key field**; for instance, is `service` unique?
4. If the key is not unique, prefer **modifying queries to pre-aggregate** or splitting panels instead of jumping straight to Join.
5. Apply `Join by field` with the appropriate mode once uniqueness is controlled.
6. Compare row counts before/after, test a key missing data in B, and check `null`s and identically named fields.
7. Only then add `Organize fields`, `Group by`, `Reduce`, or field overrides for presentation.
8. **Save/reload** the dashboard and confirm output holds steady across representative time ranges and variables.

### 12.2. JOIN Mode Does Not Fix an Incomplete Key

Switching from INNER to OUTER can **keep unmatched rows**, yet **cannot make `service` a unique key** when multiple regions or status codes remain. Likewise, styling Table colors and units does not cure fanout.

If row counts jump unexpectedly right after a Join transformation, the first step is to **temporarily disable downstream transformations** to read the raw join output. A final Table with only a few rows due to Reduce does not prove the numbers were calculated accurately.

## 13. Differences Between Join, Merge, Group by, Reduce, and Labels to Fields

Related transformations are **not synonymous**:

| Transformation/Feature | Common Purpose | Cardinality Risk |
| --- | --- | --- |
| **Join by field** | Joins frames on a shared field | Non-unique keys, mismatched grain, nulls, and unmatched rows |
| **Merge series/tables** | Combines frames on shared fields per version capabilities | Implicit keys may surprise you; identical field names are insufficient |
| **Group by** | Forms groups and computes aggregations per key | Placed **after a bad join**, it can sum already-multiplied numbers |
| **Reduce** | Collapses series/multiple values via Last/Mean/Sum | Picks an unrepresentative value due to duplicates or missing time |
| **Labels to fields** | Promotes time series labels to fields, often involving a merge step | Differing or dropped labels can distort perceived grain |
| **Organize fields** | Selects, reorders, or renames displayed fields | Hiding key fields makes bad joins harder to spot |
| **Add field from calculation** | Creates a field from others, e.g., ratios | Multiplied or grain-mismatched numerator/denominator yield wrong ratios |
| **Filter data by values** | Keeps/drops rows by condition | Filtering before join can drop one side; filtering after hides nulls |

Never use `Group by service → SUM(requests)` to “fix” a joined table where `requests` repeated three times per region. Summing **after multiplication** only polishes a wrong number. Eliminate fanout **before** calculating, or prove post-join aggregations do not double-count.

### 13.1. Align Grain First, Organize Fields Last

An appropriate pipeline once both queries return one row per service+region:

```mermaid
flowchart TD
    A["Query A: requests by service + region"] --> D["Check uniqueness per source"]
    B["Query B: 5xx by service + region"] --> D
    D --> E["Join on the right key"]
    E --> F["Compare row counts / sums / unmatched keys"]
    F --> G["Add field calculation: errors / requests"]
    G --> H["Organize fields + Unit + Thresholds"]
    H --> I["Table / Stat"]
```

If your Grafana version **cannot join composite keys cleanly**, **compute in the backend** and return a single pre-combined frame instead of stacking ad-hoc transformations.

## 14. Joining Time Series Data: Timestamps Can Also Be Non-Unique

In Time series, the `Time` field is commonly chosen as the key. However, **a timestamp does not uniquely identify a single sample** when a query returns multiple services or instances. Example:

| Time | service | requests/s |
| --- | --- | ---: |
| 14:00 | checkout | 100 |
| 14:00 | catalog | 500 |

And another table:

| Time | service | 5xx/s |
| --- | --- | ---: |
| 14:00 | checkout | 2 |
| 14:00 | catalog | 5 |

Joining **solely on Time = 14:00** can generate or pair cross-service combinations. **The logical key is `(Time, service)`**, not Time alone.

### 14.1. Query Steps and Buckets Must Match

- Prometheus Query A evaluates at `14:00:00, 14:01:00`, Query B at `14:00:30, 14:01:30`: an **inner join on exact timestamps** may be empty.
- One source uses 5-minute buckets, the other 1-minute: coarsening timestamps to hourly and joining creates N:M fanout.
- Loki logs use **event timestamps** while Tempo spans use **start times**; neither forms a unique request key from timestamp alone.
- Query A uses `Last 15 minutes`, Query B uses `Last 1 hour`: matching service and timestamp still does not make totals comparable.

When only a **snapshot of the current 5xx ratio** is needed, prefer computing numerator/denominator in **one query or queries with matching grain and window**; do not join two differently cadenced Time series via arbitrary rounding.

### 14.2. Do Not Drop Labels Just to Make a Join Match

One query `sum by (service, region)` has multiple series, while the other is `sum by (service)`. Stripping the `region` label from the first at the display layer does not distribute the second's values across regions. To get **one row per service**, aggregate both by service; to get **one row per region**, both must contain valid region data.

## 15. PromQL Vector Matching: Differs from SQL Join, Same Grain Lessons

In Prometheus, binary operations between two **instant vectors** match time series sharing corresponding labels. It **is not identical to a SQL join**: PromQL enforces vector matching rules and generally **rejects many-to-many matching** in arithmetic/comparison operators unless one side is uniquely matched.

Example computing **5xx rate by service and region** with hypothetical counter `http_requests_total`:

```promql
100 *
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Both sides aggregate to **one series per `(service, region)`**. This avoids joining two tables inside Grafana to calculate a ratio. If distinguishing multiple environments simultaneously, keep `environment` in both `sum by(...)` clauses and filter properly; never mix prod and staging.

### 15.1. Do Not Add `on(...)` or `ignoring(...)` Blindly

Suppose the numerator keeps label `instance` while the denominator is summed by service. Dividing two vectors with differing labels directly fails to match or triggers uniqueness errors. **Preferred fix:** define the intended grain and aggregate both sides compatibly, rather than rushing to add `ignoring(instance)` just to “get numbers.”

`on(service, region)` can restrict matching labels when both sides genuinely have at most one series per label tuple. However, if one side still has multiple series differing by `instance`, you do not yet have a safe one-to-one match.

### 15.2. `group_left` / `group_right` Are Not Workarounds for Duplicate Data

PromQL supports **many-to-one** or **one-to-many** matching in certain operators via `group_left`/`group_right` when an explicit relationship exists—for example, attaching unique metadata onto multiple detailed series. However, these modifiers **do not allow arbitrary arithmetic many-to-many matching**, nor do they fix a metadata vector containing duplicate series for a key assumed to be unique.

**Illustrative** example if `target_info` has exactly one `team` series per `(job, instance)`:

```promql
rate(http_requests_total[5m])
  * on(job, instance) group_left(team)
    target_info
```

This is valid and meaningful only if those labels actually exist, `target_info` enforces proper uniqueness, and `target_info`'s value is defined so multiplication does not corrupt the metric (e.g., an info metric with value 1). **Do not copy blindly into production** without checking instrumentation.

If `target_info` has two series for the same `(job, instance)`, the query raises a duplicate/matching error; this is a **signal to fix metadata or keys**, not a reason to drop all labels.

### 15.3. Missing Series and Zero Denominator

Even with valid vector matching, a 5xx series may **not exist** if the exporter has never initialized a 5xx status counter. An empty numerator can cause that region's ratio to vanish instead of showing 0%. When the denominator is 0, the ratio is undefined. Verify `up`, traffic, missing labels, and zero-series conventions before deciding how to display No data.

## 16. Loki: Log Lines and Requests Lack a Default 1:1 Key

A log line may include `service`, `region`, and `trace_id`, yet:
- **One request can emit multiple log lines**, especially with retries, middleware, and dependencies.
- **One request may emit zero log lines**, or logging may be sampled/dropped.
- One `trace_id` can appear across many log lines and spans.
- Timestamps can collide down to the millisecond; never use timestamp as a unique event key.

Example LogQL counting log lines containing `timeout` by service and region:

```logql
sum by (service_name, region) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

The result is **log lines/5m**, not automatically **HTTP failed requests/5m**. Joining this log count with Prometheus request counts on `(service, region)` may yield an arithmetically aligned Table, yet the two columns still **measure different quantities**. Never label `error_rate_pct = timeout_logs / requests` and present it as a standard HTTP 5xx SLI without proving equivalence.

**For correlation:** when real trace IDs or request IDs exist, joining or data-linking by ID can help uncover **evidence**, provided you check whether an ID spans multiple log rows. For error counting, prefer request-level metrics or proper deduplication definitions.

## 17. Tempo: Multiple Spans per Trace Are Not Multiple Requests

Tempo holds traces containing many spans. One trace ID can carry 10, 50, or hundreds of spans depending on participating services and dependencies.

If you:
1. Take a list of **request summaries** (one row per trace ID).
2. Take a list of **spans** (multiple rows per trace ID).
3. Join solely on `trace_id` and then compute `SUM(request_count)`.

Then a single request can be counted **once per span**. This is an **intentional 1:N join for investigation**, but **post-join request sums must never be used**.

Appropriate uses:
- **Trace view** to inspect the span tree and latency per dependency.
- **Span-level Table** keeping explicitly one row per `(trace_id, span_id)`.
- **Request summary** to count one row per request/trace where semantics and sampling allow.
- **Data links** to open a trace ID from instrumented metrics/logs.

Do not assume every trace represents a single unique request if traces cover other work types, and do not treat sampled traces as all request traffic. When seeing multiple spans, do not “deduplicate” with `DISTINCT trace_id` to compute arbitrary throughput; observed trace count differs from true request count unless sampling and coverage are confirmed.

## 18. A Less Obvious Fanout: Multi-Version Metadata

A dashboard has a service traffic table and a `deployment_metadata` table containing deploy history:

| service | deployment_id | version | deployed_at |
| --- | --- | --- | --- |
| checkout | d-101 | v1 | 13:00 |
| checkout | d-102 | v2 | 14:00 |
| checkout | d-103 | v3 | 15:00 |

Joining one row `checkout, 10,000 requests` on `service` against three historical records creates three rows and triples total traffic to **30,000** if summed afterward.

If the goal is attaching the **version active at request time**, you need an **effective-time / as-of join**, not merely picking whichever deploy is newest when opening the dashboard. If the goal is **current version**, select a single valid, unique row by convention (and check whether multiple active canary/rolling deploys exist).

**Do not apply `SELECT DISTINCT service` arbitrarily** when deployment versions genuinely differ. That can discard data or select an arbitrary value. To break down traffic by version, the request source must **carry a version label/attribute** or use a reliable attribution rule.

## 19. Why DISTINCT, Last, and Reduce Are Not Universal Fixes

Several “fixes” make results look cleaner without guaranteeing accuracy:

| Workaround | Why It Looks Effective | Remaining Defect |
| --- | --- | --- |
| `SELECT DISTINCT` after join | Reduces identical rows | Does not fix grain; arbitrary choice if values differ |
| `Group by service + SUM` after join | Returns one row/service | Can sum already-repeated numbers |
| `Reduce → Last` | Returns one number instead of many rows | Can pick an arbitrary duplicate or stale value |
| `Reduce → Mean` | Number looks plausible | Mean of duplicated values/ratios can have wrong weights |
| `Fill missing values → 0` | Eliminates nulls | Hides missing data; conflates absence with zero errors |
| Drop labels/fields | Cleaner table, fewer keys | Loses distinction across regions/instances/statuses |
| `topk/LIMIT 10` before join | Fewer rows, easier to read | Can drop needed groups and alter denominators |
| Reorder/hide duplicate columns | Duplicates no longer visible on screen | Does not stop downstream sums from miscalculating |

**True fixes depend on the goal:** pre-aggregate, choose complete keys, enforce source uniqueness, define proper snapshot/as-of semantics, or **do not join**. When a 1:N join is required to display detailed metadata, **never re-sum totals at the fanned-out grain**.

## 20. Time Range, Labels, and Variables Can Break Join Matching

A join that looks right on one time range may fail on another:

- Query A computes `[5m]` requests by `service, region`, Query B computes `[1h]` 5xx by the same labels. The numbers have different windows and cannot yield an error rate.
- Query A hardcodes `environment="prod"` while B uses `$environment` currently set to `staging`. Dropping environment from the key mixes them; keeping environment causes keys not to match.
- Query A returns `service="checkout"`, Query B returns `service_name="checkout"` from Loki. Differing field/label names need a meaningful mapping, not mere renaming assuming identical units.
- Query A has `region="ap"`, B has `region="ap-southeast-1"`. Before mapping, verify they genuinely cover the same scope.
- One query executes in **UTC buckets**, the other in **local-day buckets**; similar-looking timestamps/text may represent shifted windows.

### 20.1. Matching Names but Differing Observation Sets

A service at the gateway and backend both named `checkout` may count different events. Gateway 5xx numerators may include retries/redirects absent from the backend denominator; even with a unique join key, division remains semantically wrong.

**A join only preserves key correspondence; it does not guarantee the numerator is a subset of the denominator.** Accurate SLIs require defining HTTP response boundaries, labels, time ranges, and sampling/coverage.

## 21. Case Study: 5xx Rate “Drops” After Joining Tables

In a hypothetical incident, checkout production had 10,000 responses and 100 5xx errors in 15 minutes. Query A aggregated requests by region: `ap=8,000`, `eu=2,000`. Query B aggregated 5xx by status: `500=30`, `502=50`, `503=20`.

The dashboard author used **Join by field = service**, added **Add field from calculation** for `100 * errors_5xx / requests`, and applied **Group by → Sum**. The final table held multiple rows for the same service and after reduction could show around `0.67%` or another distorted figure depending on transformation behavior. Since the number was under 1%, the panel turned green.

The SRE team noticed a Prometheus error-rate panel computed directly from counters showed a different value—around **1%**. They investigated:

1. **Explore each query:** A = 2 rows by region, B = 3 rows by status; the two sources had different grains.
2. **Inspect pre-join:** each query had accurate values and identical time ranges.
3. **Inspect keys:** `service=checkout` appeared twice in A and three times in B.
4. **SQL simulation:** joining on service creates 6 rows; A requests sum to 30,000, B errors sum to 200.
5. **Check scope:** both were prod/checkout, so the root defect was **missing region/status grain in the key**, not wrong environment.
6. **Fix queries:** aggregate both A and B to service for one row/service, or query B with region added and aggregate by service+region.
7. **Recompute ratio:** from valid totals `100 / 10,000 = 1%`, then inspect each region from a region-labeled source.
8. **Add tests:** alerts or dashboard health checks for row/key counts and pre/post-change source total comparisons.

**Lesson:** a **green** error panel can stem from fanout **multiplying the denominator faster than the numerator**. Always prove grain and join keys first rather than tuning thresholds to match expected numbers.

## 22. Hands-On Lab: Deliberately Creating and Fixing Fanout

Practice on a **dashboard copy or simulated dataset**; never alter production pipelines or tables without authorization. Without a PostgreSQL data source, work through the arithmetic by hand from the tables, then apply equivalent checks to live sources in Explore/Inspect.

### Step 1 — Write Goal and Grain

Goal: “Over 15 minutes, display one row per `(service, region)` showing request count, 5xx count, and 5xx ratio.” Write down the intended key **`(environment, service, region, window)`**, same response set, and same time range.

### Step 2 — Observe Two Queries with Different Grains

Create Query A and Query B from Section 4's tables. Count A = **2 rows**, B = **3 rows**. Note A is by region and B is by status. **Do not join yet**; check whether B contains information to attribute 5xx to each region.

### Step 3 — Simulate the Bad Join

On demo SQL data, join A and B on `(environment, service)`. Predict **6 rows**, and recalculate `SUM(requests)=30,000` and `SUM(errors)=200`. In Grafana, if testing Join by field, **record the actual row count** since the transformation may behave differently from SQL; inspect field duplication and ratios.

### Step 4 — Add a Proper Region-Level Errors Table

Replace B with a source having `ap=40 errors` and `eu=60 errors` over the same 15 minutes and environment. Prove B has **one row per key**. If B lacks region metadata, **never split error counts manually**; choose service-level output instead.

### Step 5 — Fix in the Query

Prefer one of two options:
- A single SQL query `GROUP BY environment, service, region` computing both totals and errors as in Section 8.
- Two sources pre-aggregated to the same composite key before joining as in Section 9.

Confirm output has **2 rows**, total requests 10,000, and total errors 100. Ratios: ap = 0.5%, eu = 3%, overall = 1%.

### Step 6 — Test a Key Missing Environment

Create a demo where `checkout` exists in both prod and staging. If `environment` is omitted from the key, see which rows can misjoin. Restore the full key and compare.

### Step 7 — Test a Time Key

Create two time buckets `14:00` and `14:05` in both sources. Try joining solely on service: combinations multiply. Then join using matching service, region, and **aligned time bucket**. If Grafana cannot handle the required composite key, move the logic into SQL.

### Step 8 — Test Non-Unique Metadata

Insert two `region=ap` records in a metadata table contracted to have one row/region. Run `GROUP BY region HAVING COUNT(*)>1`. Observe how joins can multiply metrics; fix the metadata/contract before re-measuring.

### Step 9 — Read Back the Grafana Panel

Open **Inspect → Data** and check:
- Row counts, frame counts, and field names before/after transformations.
- Request/error values before and after joining—any repetition?
- `No data`, nulls, unmatched keys, and timestamps.
- Calculated error rate uses the right denominator and **Percent (0–100)** unit.
- Are time range, variables, labels, and Instant/Range query types appropriate?

Save the dashboard per permissions, reload, and re-verify. If managed via provisioning/Git, update the source per workflow or work on a copy.

## 23. Quick Diagnostic Table

| Symptom | Common Suspect | First Check |
| --- | --- | --- |
| Row count jumps suddenly after Join | Key has multiple records on one or both sides | `COUNT(*) GROUP BY join_key` on both A and B |
| Total requests increase while raw source stays flat | Requests attached repeatedly across region/status rows | Compare `SUM(A.requests)` before/after join |
| Error rate drops strangely as 5xx rises | Denominator multiplied more than numerator | Compare total numerator/denominator by grain |
| Service appears on multiple duplicate-named rows | Missing `region`, `instance`, or `time` | Determine each query's grain |
| `INNER JOIN` drops a service | Unmatched key, differing label/time/tenant | Check unmatched keys |
| `OUTER JOIN` has many nulls | Missing counterpart data or key mismatch | Inspect source and expected keys |
| Time join mixes data across services | Timestamp is not unique across the whole frame | Use `(Time, service)` or proper aggregate queries |
| SQL ratio right, Grafana ratio wrong | Post-query join/calculation transformation | Disable transforms one by one on a copy |
| PromQL reports duplicate matches | Vector matching not unique on one side | Aggregate/adjust matching labels, check `group_left` |
| Loki log count differs from HTTP error count | One request emits multiple logs or sampling | Check event definition and coverage |
| Tempo span count exceeds request count | One trace has multiple spans | Count at proper request/trace grain if appropriate |
| Metadata join doubles rows | Dimension table has duplicate version/shard keys | Check uniqueness and effective time |
| `DISTINCT` shrinks row count yet ratio stays wrong | Dropping rows does not fix attribution | Redesign grain before joining |
| Chart only wrong on long ranges | Differing time buckets, duplicate timestamps | Check step, window, and label dimensions |
| Top 10 shifts after join | Fanout/limit/sort executed out of order | Aggregate and rank on valid sets before LIMIT |

## 24. Checklist and Self-Assessment Questions

### 24.1. Pre-Publish Checklist for Panels with Joins

- [ ] Clearly defined **what one row/series in A and B represents**.
- [ ] Documented the desired **output grain** after joining.
- [ ] Know **which dimensions form the join key**, beyond just identically named fields.
- [ ] Verified **key uniqueness on each side** for a 1:1 target.
- [ ] When 1:N is intentional, ensured **side-1 metrics are never summed after fanout**.
- [ ] Eliminated or controlled **unintended N:M** before calculating.
- [ ] If a time dimension exists, buckets/windows/steps are **aligned and share the same timezone**.
- [ ] Never joined prod/staging or different clusters/regions just because service names match.
- [ ] Numerator and denominator of ratios come from the **same set, same time, and same grain**.
- [ ] Compared **row count, distinct join keys, pre/post sums, and unmatched keys**.
- [ ] Understand how `Join by field` mode behaves in the active Grafana version.
- [ ] Never used `Group by`, `Reduce`, `DISTINCT`, or `Fill 0` to mask duplicate or missing data.
- [ ] PromQL vector matching uses valid labels/aggregation, not `group_left` as a workaround.
- [ ] Never counted **Loki log lines** or **Tempo spans** as request-level metrics without a valid definition.
- [ ] Checked **Explore/Inspect** across representative time ranges, variables, and No data cases.
- [ ] Dashboard saved/synced via provisioning with proper permissions and verified after reload.

### 24.2. Questions

**Question 1 — fanout:** A has 4 rows for the same `service`, B has 3 rows for that `service`. With a SQL inner join solely on `service`, how many output rows result? How many times is each A row's value repeated?

**Question 2 — keys:** A is by `(environment, service, region)` and B is by `(environment, service, status_code)`. Why can't per-region error rates be determined simply by joining on service, even when all numbers are valid numerics?

**Question 3 — ratios:** With ap having 8,000 requests/40 errors and eu having 2,000 requests/60 errors, compute each region's ratio and the overall ratio. Why does averaging the two ratios fail to produce the right total?

**Question 4 — metadata:** A `service_metadata` table has three deployment versions for checkout. How does joining traffic on `service` and running `SUM(requests)` fail? When is an as-of join or selecting the active version needed?

**Question 5 — PromQL:** Dividing two vectors by service errors out because one side still has the `instance` label and multiple series per service. Describe a grain-based fix instead of blindly adding `ignoring(instance)` or `group_left`.

**Question 6 — Grafana:** Independent Queries A/B return accurate numbers, yet after `Join by field` and `Group by SUM`, total requests double. Outline the diagnostic sequence across panel editor, Inspect, and the data source.

### 24.3. Guided Answers

- **1:** SQL inner join yields **4 × 3 = 12 rows** when all share the key; each A row appears **3 times**.
- **2:** B lacks the region dimension; there is no basis to allocate status-level errors across regions. You need error data with regions, or choose service-level grain.
- **3:** ap = **0.5%**, eu = **3.0%**, overall = `100 × (40 + 60) / (8000 + 2000) = 1.0%`; simple mean is **1.75%**, wrong because traffic volumes differ.
- **4:** A traffic row repeats across three versions, tripling the sum; use metadata with a unique key matching the goal, or effective-time filtering when history is needed.
- **5:** Decide explicitly between service-level or instance-level. Aggregate both sides to the same grain using `sum by(...)` before dividing; use vector matching modifiers only when a genuine 1:1 or N:1 relationship is known.
- **6:** Inspect field names/labels, rows per join key, and totals for A/B pre-join; disable post-join transformations on a copy; verify the join field, output row counts, and unmatched keys; fix grain at the data source or aggregate properly pre-join; re-verify ratios and scope.

**Key takeaway:** **non-unique join keys make rows appear structurally valid while being quantitatively wrong**. Before joining, know **what a row is, which key identifies it, the maximum rows per key on each side, and whether post-join sums retain their meaning**. In Grafana, seeing full columns never substitutes for checking uniqueness, time alignment, numerator/denominator correspondence, and source cross-checks.

# Reconciling Post-Join Results Against Source Data to Avoid Drops or Double-Counting

## Lesson Objectives

A Grafana dashboard evaluates the health of three services: `checkout-api`, `payment-api`, and `catalog-api`. Query A returns HTTP requests/second, Query B returns HTTP 5xx/second, and Query C pulls service owners from SQL. After adding a **Join by field** transformation, the table looks spotless: one row per service, complete with colors and error percentages. Yet `catalog-api` disappeared because it lacked a matching row in Query B. In another edit, a service appeared across multiple pods and status codes, causing the join to produce extra rows; total requests in the Table tripled even though real traffic stayed flat.

These are two opposite failure modes:

- **Post-join data loss:** Keys or data points present at the source vanish from output, commonly due to Inner joins, filters, transforms, or mismatched timestamps.
- **Post-join double-counting:** Records multiply across 1:N or N:M relationships; `SUM`/`COUNT` over the output no longer matches source figures.

Most dangerous of all, the table **throws no error**. Numbers look plausible, yet can cause operations teams to miss a service losing telemetry, miscalculate error ratios, or escalate an incident to the wrong service.

This lesson belongs to the **Data Joining and Calculations** chapter in the `OBSERVABILITY_VISUALIZATION_GRAFANA` module on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Identify the **observation unit (grain)**, **join key**, data types, and timestamps of each source result.
2. Reconcile **row counts, key sets, per-key values, and valid totals** before and after Merge or Join.
3. Recognize defects caused by **Inner/Outer joins**, non-unique keys, N:M row multiplication, implicit filtering, nulls, and schema drift.
4. Establish **verification invariants** and pass/fail criteria tailored to each join type instead of applying one `SUM` to everything.
5. Distinguish **rows dropped by joining** from **sources having no series**, **No data**, **measured 0**, and **stale data**.
6. Verify time-series joins by **timestamp, step, range window, timezone, and ingestion lag**.
7. Compute and validate **error ratios** without mismatching numerators/denominators, summing p95s, or multiplying log events.
8. Use **Explore, Query inspector, Inspect → Data**, and transformation chains to isolate the first divergent step.
9. Practice with Prometheus, Loki, SQL, and Tempo; recognize when to verify in the backend or use data links instead of fragile joins.
10. Build regression tests and checklists for dashboards managed via provisioning.

> **Principle:** **Never trust a joined table merely because it renders without errors.** First verify that every source entity is properly preserved, every output row traces back to valid sources, and every calculation retains its intended meaning.

---

## 1. Define Exactly What You Are Comparing

You cannot verify missing records or double-counting without understanding **what entity** a row or data point represents.

### 1.1. Grain: Level of Detail of the Data

Common data shapes:

| Source/Result | Grain | Candidate Key |
| --- | --- | --- |
| SQL inventory | One row per service in an environment | `(environment,service)` |
| Prometheus Instant after `sum by(service)` | One value/series/service at evaluation timestamp | `service` + evaluation time |
| Prometheus Range query by service | Multiple samples/time/service | `(service,Time)` |
| HTTP metrics by region | One sample/region/service/time | `(service,region,Time)` |
| SQL request log | One row per request attempt | `request_attempt_id` |
| Loki log lines | One line/event in a stream | Log event identity, if present |
| Tempo spans | One row per span when tabulated | `(trace_id,span_id)` |
| Traces | One trace composed of many spans | `trace_id`, though not inherently one row/trace |

**Never join datasets of different grains and assume they have matching row counts.** For instance, service-wide requests are not per-region requests; a trace is not a span; a log line is not an HTTP request.

### 1.2. Four Layers to Reconcile

1. **Source:** What did the data source actually return? Which query, time range, labels, and types?
2. **Normalization:** Were Convert field type, Labels to fields, Reduce, Group by, Rename, or Filter applied pre-join?
3. **Join:** On which keys/frames did Join by field, Merge series/tables, Join by labels, or Concatenate fields operate?
4. **Post-processing:** Were Add field from calculation, Filter, Organize, Value mappings, Display names, or post-join reductions applied?

A loss at Layer 2 **is not a Join bug**. A bad calculation at Layer 4 **does not prove pre-join data was wrong**. Pinpoint the **first step** where output diverges from the data contract.

### 1.3. What Is an Invariant?

A **verification invariant** is a property expected to **hold true** across a clearly defined data transformation.

For example, if A has strictly one row/`service` and B also has strictly one row/`service`, and you perform an Inner join on `service`:

- Output key set must equal the **intersection** of A's and B's key sets.
- Each key in the intersection must appear **exactly once**.
- Numeric values on each output row must **equal corresponding source values**.
- Output row count must equal the **number of shared keys**, not A+B row counts.

If you want to keep all inventory services, **Inner join cannot satisfy a keep-all-keys invariant** whenever metric B lacks a service. You must switch join type or redesign.

### 1.4. No Single Total Invariant Fits Every Join

For a 1:1 join preserving all A keys, the sum of an additive A field **can** remain conserved. However:

- Inner join intentionally drops unmatched keys, so a lower sum is **expected by join logic**, even if **wrong for operational goals**.
- A 1:N join repeats side-1 attributes; summing those attributes post-join **is no longer valid**.
- Percentages, averages, p95/p99, latency histograms, and unique counts **cannot be summed directly** like request counts.
- Time series using `rate` and range queries contain overlapping window samples; summing all points does not yield total requests over the interval.

Write invariants **specific to grain and metric type** before choosing a join.

---

## 2. Running Example: Three-Service Table

We use two snapshot tables at the same evaluation time, both already aggregated to one row/service in production.

**Query A — HTTP requests per second**

| service | request_rate |
| --- | ---: |
| checkout-api | 120 |
| payment-api | 80 |
| catalog-api | 30 |

**Query B — HTTP 5xx requests per second**

| service | error_rate |
| --- | ---: |
| payment-api | 8 |
| checkout-api | 3 |
| legacy-api | 1 |

The goal is a Table for spotting errors, yet the data has two unmatched keys:

- `catalog-api` exists only in A.
- `legacy-api` exists only in B.

### 2.1. Source Checks

- Row count A = **3**, key count A = **3**.
- Sum `request_rate` A = **120 + 80 + 30 = 230 req/s**.
- Row count B = **3**, key count B = **3**.
- Sum `error_rate` B = **8 + 3 + 1 = 12 req/s**.
- Key intersection = **checkout-api, payment-api** (2).
- Only in A = **catalog-api** (1).
- Only in B = **legacy-api** (1).
- Key union = **4 services**.

### 2.2. Inner Join on Service

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 120 | 3 |
| payment-api | 80 | 8 |

Row count is **2**, matching the key intersection. However, table sums:

- `SUM(request_rate) = 200 req/s`, **different from 230** in A.
- `SUM(error_rate) = 11 req/s`, **different from 12** in B.

Do not jump to “Grafana dropped 30 req/s and 1 req/s due to a bug.” That is the **expected consequence of Inner join**: unmatched keys are removed. The operational question is: **Is it acceptable to omit `catalog-api` and `legacy-api` from this dashboard?**

If the dashboard is meant to audit telemetry completeness, the answer is usually **no**.

### 2.3. Tabular Outer Join on Service

An equivalent Outer operation retaining the union of keys looks like:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 120 | 3 |
| payment-api | 80 | 8 |
| catalog-api | 30 | null |
| legacy-api | null | 1 |

Here:

- Sums of **non-null** values remain **230** for A and **12** for B, **provided** keys are unique with no row multiplication.
- `error_rate = null` for catalog-api means **no matching value** from B, not zero by default.
- `request_rate = null` for legacy-api prevents computing an error ratio.

**Note:** Depending on version and data frame type, Grafana Join by field may expose **Outer (tabular)** or other modes. Never assume the UI supports every SQL Join variant; inspect actual outputs.

### 2.4. Error Ratios Computed Only When Both Measurements Are Valid

| service | Formula | Result |
| --- | --- | --- |
| checkout-api | `3 / 120` | **0.025 = 2.5%** |
| payment-api | `8 / 80` | **0.1 = 10%** |
| catalog-api | `null / 30` | **Undefined**, not automatically 0% |
| legacy-api | `1 / null` | **Undefined**, not automatically 100% |

If Query B lacks a series for `catalog-api` because the 5xx counter is uninitialized, confirm the telemetry contract. If Query B failed due to lost scrapes, filling 0 hides the exact outage needing detection.

---

## 3. Join Types and Invariants to Verify

| Operation | Common Intent | Invariant to Check |
| --- | --- | --- |
| **Inner join by key** | Keys present on both sides only | Output keys = intersection; no mismatched key pairs |
| **Outer join tabular** | Keep unmatched keys per supported mode | Output keys match expected set; null for missing sides |
| **Merge series/tables** | Combine rows/fields sharing common fields | Shared fields truly identify the same row; no false merges |
| **Join by labels** | Use series label metadata as Table key/root | Labels remain complete, share grain, no unexpected duplicates |
| **Concatenate fields** | Place fields from frames into one output | Never treat row index as a join key without guarantees |
| **Reduce → Join** | Collapse series then join snapshots | Each reduced value has clear window, freshness, and key |
| **Join in SQL/backend** | Explicit keys/conditions/join type in query | Check constraints, cardinality, null policy |

Do not stack every transformation into one panel. **Verifiable simplicity** beats an opaque multi-step chain.

### 3.1. Inner Join Is Not Necessarily “Wrong Data Loss”

If the goal is “show only services having **both request and error metrics**,” an Inner join dropping one-sided services matches design. However, title and description must clarify the scope, e.g.:

> “Services with both metrics present; see the telemetry coverage panel to detect missing series.”

If the goal is “list **all production services**,” an Inner join across two metric sets fails that goal. Distinguishing **mathematically valid** from **operationally right** is essential.

### 3.2. Concatenate Fields Does Not Prove Row Correspondence

Two tables having 3 rows each does not mean row #1 belongs to the same service. Choosing Concatenate merely to pull in columns can align positions with no semantic link. A **row-order reversal test** on one source immediately catches positional misjoins.

### 3.3. Merge Differs from Join by Field

Merge series/tables uses shared fields to combine data. If A and B both contain `Value`—one being requests/s and the other errors/s—identical names are no proof they should merge. Set explicit aliases and inspect shared fields before Merging.

### 3.4. Do Not Treat SQL JOIN Semantics as a Guarantee for All Grafana Transforms

Grafana operates on various data frame shapes, and handling of duplicates and nulls can differ from SQL statements. Outside SQL, frames also carry labels or multiple numeric fields. Therefore, use **SQL examples** to teach cardinality, yet **verify transformation outputs in your running Grafana instance** using Inspect/preview.

---

## 4. Pre-Join Input Checks

A join cannot be verified without recording baseline input facts.

### 4.1. Inventory Sheet per Query

| Attribute | Query A | Query B |
| --- | --- | --- |
| Data source | Prometheus | Prometheus or other source |
| Query refId | A | B |
| Return mode | Range/Instant/Table? | Range/Instant/Table? |
| Grain | `(service,evaluation_time)` | `(service,evaluation_time)` |
| Key | `service` | `service` |
| Rows/series | 3 | 3 |
| Duplicates on key | 0 | 0 |
| Key set | checkout, payment, catalog | payment, checkout, legacy |
| Numeric field | `request_rate` | `error_rate` |
| Unit | requests/s | errors/s |
| Timestamp/freshness | Evaluation time | Evaluation time |
| Missing policy | Check scrape | Check error metric |
| Query errors | None | None |

If A is **Instant** while B is **Range**, this pair is not yet a valid snapshot comparison. If A includes `region` while B sums service-wide, keys do not share the same grain.

### 4.2. Keys Must Be Stable, Not Convenience Display Fields

Candidates:

- `service` — sufficient when each service has one row in one fixed environment.
- `(environment,service)` — required when both production and staging appear.
- `(service,region)` — required when regions for the same service have distinct values.
- `(service,instance,Time)` — may be required for per-instance time series.
- `trace_id` — identifies a trace; **does not uniquely identify a span or log event**.

Never join on a viewer-formatted `Display name` if names can collide or shift with variables. Preserve technical keys until joining finishes.

### 4.3. Matching Types and Key Values

In A, `service_id` is `"00123"` (String); in B, `123` (Number). Casting A to Number drops leading zeros. Never “fix” a mismatch with Convert field type if `00123` and `123` are distinct IDs.

Similarly:

- `checkout-api` differs from `Checkout-API` under case-sensitive matching.
- `checkout-api` differs from `checkout-api ` with a trailing space.
- A timestamp String with unclear timezone cannot safely join against UTC Time.

Normalize only when backed by the source's **identity contract**.

### 4.4. Pre-Join Key Uniqueness

For a one-row-per-service goal, check:

\[
\text{count rows} = \text{count distinct services}
\]

This must hold **on both sides**, or else the 1:N side must be explicitly justified. Never use an arbitrary Group by/Reduce to suppress duplicates if those rows actually represent different regions or time buckets.

---

## 5. One-to-One, One-to-Many, and Many-to-Many Relationships

### 5.1. Row Multiplication from Non-Unique Keys

Query A — Requests/s by pod:

| service | pod | request_rate |
| --- | --- | ---: |
| checkout-api | pod-a | 40 |
| checkout-api | pod-b | 60 |

True total requests/s from A = **100**.

Query B — Errors/s by HTTP status:

| service | status | error_rate |
| --- | --- | ---: |
| checkout-api | 500 | 1 |
| checkout-api | 502 | 2 |
| checkout-api | 503 | 3 |

True total errors/s from B = **6**.

Executing a SQL-style join on `service` when both sides have multiple rows for that key can yield:

\[
2 \times 3 = 6 \text{ rows}
\]

The post-join table can hold 6 combinations:

| pod | status | request_rate | error_rate |
| --- | --- | ---: | ---: |
| pod-a | 500 | 40 | 1 |
| pod-a | 502 | 40 | 2 |
| pod-a | 503 | 40 | 3 |
| pod-b | 500 | 60 | 1 |
| pod-b | 502 | 60 | 2 |
| pod-b | 503 | 60 | 3 |

Then:

- `SUM(request_rate) = 40×3 + 60×3 = 300`, **triple** source A.
- `SUM(error_rate) = (1+2+3)×2 = 12`, **double** source B.

True figures remain **100 req/s** and **6 err/s**. Computing a ratio from multiplied sums gives `12/300 = 4%`, **different from the true `6/100 = 6%`**. This example is crucial because **division does not cancel out duplication bugs**; numerator and denominator can be multiplied by different factors.

**Grafana note:** Panel transformations may handle duplicates differently from this SQL model. This table illustrates the N:M mechanism to guard against; **never assert every Join by field version produces exactly six rows**. Always observe real outputs.

### 5.2. Three Ways to Resolve

**Approach 1 — Aggregate to a common grain before joining**

- A: `sum by(service)` → 100 requests/s.
- B: `sum by(service)` → 6 errors/s.
- 1:1 join on service.
- Ratio = 6%.

**Approach 2 — Join on the full key if matching data exists**

If both A and B break down by `(service,pod)`, join on both fields, not just service. However, if B breaks down by `status` without pod, **you cannot infer per-pod errors**.

**Approach 3 — Keep in separate panels**

When needing per-pod request rates alongside per-status error breakdowns, use two panels. Never force a `pod×status` table when no underlying source actually records that joint breakdown.

### 5.3. One-to-One Must Still Be Tested

Data that “usually has one row/service” is not guaranteed unique. Queries can start returning multiple rows when:

- Adding variable `region=All`.
- A deployment scales up an extra pod.
- A metric emits a new `status` label.
- SQL GROUP BY adds `environment`.
- A duplicate ETL/batch job writes two rows for the same key.

Uniqueness tests must cover **all expected variable selections**, not just one screenshot.

### 5.4. Risk of Summing a Side-1 Attribute

Suppose an inventory table holds `service,monthly_budget` with one row/service, while a log summary has five rows/service by day. Joining inventory to the log summary **repeats `monthly_budget` five times**. `SUM(monthly_budget)` over the output is wrong even when displaying budget beside each day makes visual sense.

Explicit invariant: **Monthly budget is a service-level attribute and must never be SUMmed across daily post-join rows.** You may display `MAX(budget)` at service level when the contract guarantees it is constant, or re-aggregate at the proper grain—never by guesswork.

---

## 6. Key Sets: Finding What Disappeared

Comparing sums is insufficient. Two errors can cancel each other out, leaving post-join totals identical to source totals even when specific services got swapped.

### 6.1. Key Sets That Matter

Let:

- \(K_A\): set of keys from A.
- \(K_B\): set of keys from B.
- \(K_O\): set of keys in output.

Determine:

- **Intersection:** \(K_A \cap K_B\).
- **Union:** \(K_A \cup K_B\).
- **Only in A:** \(K_A \setminus K_B\).
- **Only in B:** \(K_B \setminus K_A\).

With `checkout, payment, catalog` and `payment, checkout, legacy`:

| Set | Result |
| --- | --- |
| `A∩B` | checkout, payment |
| `A∪B` | checkout, payment, catalog, legacy |
| `A\B` | catalog |
| `B\A` | legacy |

### 6.2. Test Matrix by Join Mode

| Goal | Expected Output Key Set |
| --- | --- |
| Only data present in both sources (Inner) | `K_A ∩ K_B` |
| All keys from at least one source (full/Outer equivalent) | `K_A ∪ K_B` |
| Retain every service from inventory A (Left semantics) | `K_A` |
| Spot data present in metric B yet missing from inventory | `K_B \ K_A` |

Grafana Join by field does not necessarily provide every SQL mode directly; when **exact Left semantics** are required, consider SQL/backend joins or an explicit test plan.

### 6.3. Testing via SQL at the Source

Suppose A and B are two snapshot tables with unique `service` keys.

```sql
SELECT a.service
FROM request_snapshot AS a
LEFT JOIN error_snapshot AS b
  ON a.service = b.service
WHERE b.service IS NULL;
```

This finds keys **only in A** in a simple setting with non-null B keys. To audit both sides when null keys may exist, handle null/uniqueness per contract rather than treating this snippet as a universal check for every schema.

### 6.4. Never Substitute `COUNT(*)` for Set Comparison

It is possible that:

- Source A has 3 services.
- Output also has 3 rows.
- Yet `catalog-api` vanished while `payment-api` was duplicated twice.

**Row counts match, yet the key set is wrong.** Always combine **row count + distinct-key count + key-set difference + per-key value comparison**.

---

## 7. Checking Sums: When Conserved and When Not

### 7.1. For Additive Quantities

For example, request counts over non-overlapping buckets already aggregated to the right grain:

\[
\text{Total requests}_{A}
= \sum_{k \in K_A} \text{requests}(k)
\]

If a join is intended to keep exactly one row per key of A, the sum of the request field post-join **must equal** A's sum (within the defined scope and null-exclusion rules).

However, when using Inner join and B lacks `catalog`, a drop of 30 is **expected by mode** and needs explanation rather than immediately blaming a bug.

### 7.2. Pre/Post Sums Help Only Within the Same Scope

Never compare:

- A as `requests/s` at timestamp 10:00.
- Output with 60 per-minute samples summed across the entire time range.
- Or A counted over 15 minutes against B rated over 5 minutes.

Summing **rate samples over time** does not directly equal request count; proper integration/`increase` and counter interpolation semantics are required. Align scope, time range, interval, and unit before reconciling.

### 7.3. Never Sum p95 or Take Simple Averages

Suppose two regions:

- Region A: 100 requests, p95 = 200 ms.
- Region B: 10,000 requests, p95 = 900 ms.

Never calculate **service p95 = (200 + 900)/2 = 550 ms**. Quantiles do not combine linearly like counts. Use histograms/quantile sketches with valid aggregation methods, or raw distributions if stored.

Similarly, never take the Mean of two averages when sample counts differ. Overall mean requires **sums and counts**, then dividing:

\[
\text{mean}=\frac{\sum_i \text{sum}_i}{\sum_i \text{count}_i}
\]

Table joins must preserve aggregate types and weights.

### 7.4. Distinct Counts Are Not Simply Additive

One user or trace can appear across multiple shards or regions. Per-region `COUNT(DISTINCT user_id)` cannot be summed directly to yield global unique users if users span regions.

Verify using global distinct sources or proper sketching methods; a Merge transformation cannot deduplicate entities globally on its own.

### 7.5. Tolerance When Comparing Floating-Point Numbers

Prometheus `rate`, SQL floating point, and transformations can differ slightly due to rounding, step, or estimation.

Instead of demanding strict `A===B`, define:

\[
|A-B| \le \epsilon_{\text{abs}}+\epsilon_{\text{rel}}\cdot \max(|A|,|B|)
\]

Select tolerances matching business needs and tool precision; never set tolerances wide enough to hide 2× or 3× duplication bugs. **A 100% discrepancy from join duplicates is not “rounding error.”**

---

## 8. Time Verification: Matching Clock Time Does Not Mean Matching Observations

### 8.1. Time Keys Must Represent Real Instants

Two strings:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
```

represent the exact same instant. If one Time column is parsed as a timezone-naive string or wrong epoch scale, joining by Time drops pairs despite simultaneous events.

Verify:

1. Is timestamp type **Time** or String?
2. Source timezone/offset?
3. Epoch seconds, milliseconds, microseconds, or nanoseconds?
4. Timestamp precision?
5. Is bucket rounding or truncation applied?

### 8.2. A 30-Second Step Offset Makes Inner Join Empty

Query A:

| Time | requests/s |
| --- | ---: |
| 10:00:00 | 120 |
| 10:01:00 | 130 |
| 10:02:00 | 125 |

Query B:

| Time | errors/s |
| --- | ---: |
| 10:00:30 | 3 |
| 10:01:30 | 4 |
| 10:02:30 | 2 |

When joining on **Time equality**, timestamps do not intersect. Inner join returns **0 rows**. Outer join keeps six timestamps, each with one null field.

Never treat `10:00:00` and `10:00:30` as the same point just because they are “close.” Define resampling/bucketing and measurement semantics explicitly.

### 8.3. Different Rate Windows Also Break Comparisons

`rate(http_requests_total[5m])` and `rate(http_requests_total[1m])` both evaluated at 10:00 can differ because they measure over different windows. Joining on Time proves only **equal evaluation timestamps**, not **equal measurement windows**.

When computing ratios, prefer:

- Identical query step and evaluation time.
- Identical range window.
- Identical filters and labels.
- Numerator and denominator from the same population.

### 8.4. Late-Arriving Data

A Loki log event carries timestamp 10:00 yet is ingested at 10:03. Querying Prometheus at 10:01 and Loki at 10:05 sees different completeness. Refreshing a snapshot later can change row counts.

Therefore:

- Reconcile using an **absolute time range** when reproducing incidents.
- Record query execution time, refresh, backend ingestion lag, and source retention.
- Never blame a Join for data loss when one source has not finished ingesting yet.
- For stable metrics, apply a policy-backed time offset/delay, explicitly noting the dashboard looks slightly into the past.

### 8.5. Instant Queries and Nearest Samples

A Prometheus Instant query at 10:00 evaluates at that timestamp and may pull a preceding sample within lookback limits. Two series returned at the same evaluation timestamp **were not necessarily scraped at the exact same millisecond**.

When comparing snapshots, verify telemetry freshness or last-sample timestamps whenever operational decisions depend on recency. Joins do not detect one-sided staleness automatically.

### 8.6. Do Not Fill Nulls with Zero Just to Keep Lines Continuous

After an Outer join, if errors/s is missing at 10:01, filling 0 artificially depresses the ratio. `null` means **no matched value**, not an observation of 0 errors. Any interpolation or fill policy must document its assumptions and verify valid inference.

---

## 9. Source-Specific Verification Methods

### 9.1. Prometheus: Vector Labels Matter More Than Series Order

Prometheus returns samples and labels. Example request and error metrics by service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api|catalog-api"
  }[$__rate_interval])
)
```

Errors:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5..",
    service=~"checkout-api|payment-api|catalog-api"
  }[$__rate_interval])
)
```

Cross-check:

- Do both outputs share the same `service` label set?
- Are series missing solely on the errors side?
- Are unintended labels like `status`, `instance`, or `region` left behind?
- Do Queries A/B use the same `$__rate_interval` and time range?
- Was a series hidden post-query by transformations or legend toggles?
- Is any service's `up` or scrape health down?

### 9.2. Compute in PromQL to Avoid UI Joins

When both metrics live in the same source with matching labels, compute the ratio directly:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

This expression relies on **label-based vector matching over output labels**. Both sides aggregate by service. Still verify:

- Services lacking an error series **may not appear**, rather than automatically showing 0%.
- Zero denominators do not yield meaningful ratios.
- Both sides share the same population and environment filter.
- `sum by(service)` drops region; for per-region ratios, use `sum by(service,region)` on both sides.
- Metrics and scrape health must be intact.

Computing in PromQL reduces UI Join complexity, yet **does not eliminate QA responsibilities**.

### 9.3. Loki: One Log Line Is Not One Request

A LogQL query:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

returns **matching log lines** in a 5-minute window. If one request logs three lines, three log lines are not three requests. If logs are sampled, some requests never appear.

Never join log counts with HTTP request counts and call the ratio “timeout request rate” without a 1:1 mapping. To compare correlation only, place two series/panels over the same time range and label their distinct units.

### 9.4. Tempo: A Trace Contains Many Spans

One trace may contain 20 spans alongside one corresponding log event. Joining log rows with a spans table solely on `trace_id` multiplies one log into 20 rows. Post-join `COUNT(log_rows)` inflates even though the log source is unchanged.

When the goal is **opening a trace to investigate**, a **Data link** from the log row to Tempo carrying the intact trace ID is far clearer. For trace statistics, define **one row/trace**, root span, duration, or metrics-generator semantics before joining.

### 9.5. SQL: Verify Keys and Sums at the Backend

SQL is ideal for checking:

- `COUNT(*)` before/after.
- `COUNT(DISTINCT key)`.
- `GROUP BY key HAVING COUNT(*) > 1`.
- `LEFT JOIN ... WHERE other.key IS NULL`.
- `SUM(metric)` at the exact grain.
- Multi-key composite joins.

If a dashboard combines Prometheus and SQL, no single backend can test everything together. Create **small control datasets with known outputs** in Grafana while verifying each source independently where authorized.

---

## 10. Illustrative SQL: Detecting Unmatched and Duplicate Keys

Below are **self-contained** PostgreSQL examples using `VALUES` to construct simulated data so the verification logic is clear. They neither read nor modify production databases.

### 10.1. A/B Sources and Full Key Audit

```sql
WITH
requests(service, request_rate) AS (
  VALUES
    ('checkout-api', 120.0),
    ('payment-api',  80.0),
    ('catalog-api',  30.0)
),
errors(service, error_rate) AS (
  VALUES
    ('payment-api',  8.0),
    ('checkout-api', 3.0),
    ('legacy-api',   1.0)
)
SELECT
  COALESCE(r.service, e.service) AS service,
  r.request_rate,
  e.error_rate,
  CASE
    WHEN r.service IS NULL THEN 'ONLY_ERRORS'
    WHEN e.service IS NULL THEN 'ONLY_REQUESTS'
    ELSE 'MATCHED'
  END AS match_status
FROM requests AS r
FULL OUTER JOIN errors AS e
  ON r.service = e.service
ORDER BY service;
```

Expected:

| service | request_rate | error_rate | match_status |
| --- | ---: | ---: | --- |
| catalog-api | 30 | null | ONLY_REQUESTS |
| checkout-api | 120 | 3 | MATCHED |
| legacy-api | null | 1 | ONLY_ERRORS |
| payment-api | 80 | 8 | MATCHED |

**Purpose:** Not only shows the joined table, but also flags **which keys are missing on which side**. Only after keys are confirmed unique and properly joined should field sums be reconciled.

### 10.2. Detecting Non-Unique Keys

```sql
WITH errors(service, status, error_rate) AS (
  VALUES
    ('checkout-api', 500, 1.0),
    ('checkout-api', 502, 2.0),
    ('checkout-api', 503, 3.0),
    ('payment-api',  500, 1.0)
)
SELECT
  service,
  COUNT(*) AS rows_per_service,
  SUM(error_rate) AS error_rate_total
FROM errors
GROUP BY service
HAVING COUNT(*) > 1
ORDER BY rows_per_service DESC;
```

`checkout-api` has **3 rows** by status. To join at one row/service, B must **aggregate by service** first, or the join must include status matching A.

### 10.3. Reconciling Pre-/Post-Join Totals

```sql
WITH
requests(service, request_rate) AS (
  VALUES
    ('checkout-api', 120.0),
    ('payment-api',   80.0),
    ('catalog-api',   30.0)
),
errors(service, error_rate) AS (
  VALUES
    ('payment-api', 8.0),
    ('checkout-api', 3.0),
    ('legacy-api', 1.0)
),
joined AS (
  SELECT
    COALESCE(r.service, e.service) AS service,
    r.request_rate,
    e.error_rate
  FROM requests AS r
  FULL OUTER JOIN errors AS e
    ON r.service = e.service
)
SELECT
  (SELECT COUNT(*) FROM requests) AS rows_a,
  (SELECT SUM(request_rate) FROM requests) AS sum_a,
  (SELECT COUNT(*) FROM errors) AS rows_b,
  (SELECT SUM(error_rate) FROM errors) AS sum_b,
  (SELECT COUNT(*) FROM joined) AS rows_joined,
  (SELECT SUM(request_rate) FROM joined) AS sum_a_in_join,
  (SELECT SUM(error_rate) FROM joined) AS sum_b_in_join;
```

Expected:

| rows_a | sum_a | rows_b | sum_b | rows_joined | sum_a_in_join | sum_b_in_join |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 230 | 3 | 12 | 4 | 230 | 12 |

**This check fits when inputs have one row/key and the join does not multiply rows.** Do not apply verbatim to 1:N datasets or joins intended to filter keys.

### 10.4. Counting Keys Without Confusing Nulls

`COUNT(DISTINCT service)` in SQL ignores nulls. If `service` can be null, the “rows = distinct keys” rule must also **count null keys** and enforce an invalid-key policy.

Simple check:

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(service) AS non_null_keys,
  COUNT(DISTINCT service) AS distinct_non_null_keys,
  COUNT(*) - COUNT(service) AS null_keys
FROM request_snapshot;
```

If null keys exist, never treat null as a valid service that matches all other null rows together. Clean the data or explicitly exclude them from validation.

---

## 11. SQL Composite Keys: Checking by Environment, Region, and Bucket

Suppose a system has two environments `prod`/`staging`, two regions, and 5-minute bucketed data. Service name alone cannot uniquely identify a row.

### 11.1. Right Key

Example key:

```text
(environment, service, region, bucket_start)
```

If SQL joins solely `ON a.service = b.service`, a production row can pair with staging, and 10:00 can pair with 10:05.

### 11.2. Illustrative Query

```sql
SELECT
  a.bucket_start AS "time",
  a.environment,
  a.service,
  a.region,
  a.requests,
  b.errors
FROM request_buckets AS a
LEFT JOIN error_buckets AS b
  ON  a.bucket_start = b.bucket_start
  AND a.environment = b.environment
  AND a.service = b.service
  AND a.region = b.region
WHERE $__timeFilter(a.bucket_start)
ORDER BY a.bucket_start, a.environment, a.service, a.region;
```

Points to check:

1. Does each table have at most one row per **complete composite key**?
2. Do `bucket_start` values share timezone and bucket size?
3. When an error bucket is missing, is there an observed `errors=0` row or a `NULL` from an absent row?
4. Do late-arriving rows alter bucket 10:00 after a later refresh?
5. Does total `requests` from A still equal total `requests` after LEFT JOIN?
6. If not, inspect duplicates in B before blaming Grafana.

### 11.3. Composite Key Uniqueness Check

```sql
SELECT
  environment,
  service,
  region,
  bucket_start,
  COUNT(*) AS row_count
FROM error_buckets
GROUP BY
  environment,
  service,
  region,
  bucket_start
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
```

If this returns rows, determine whether it is a **data defect** or an omitted dimension (e.g., `status_code`). Never pick `MAX(errors)` arbitrarily to hide duplicates without knowing the measurement logic.

### 11.4. Right Ratio for Metric Type

If A and B contain **counts over the same non-overlapping buckets**, bucket ratio is:

\[
\text{error\_ratio}=\frac{\text{errors}}{\text{requests}}
\]

If A and B contain **counter-derived rates**, compute with matching-window and matching-label rate formulas. Never mix a 5-minute count with a 1-minute rate and expect a valid ratio.

---

## 12. Inspecting Grafana Joins Step by Step Through Transformations

Grafana can return varying data frames for queries. To isolate bugs, inspect step by step instead of looking only at the final table.

### 12.1. Verification Flow

```mermaid
flowchart TD
  A["Query A and Query B"] --> B["Capture raw response<br/>rows, labels, keys, units, time"]
  B --> C["Check key uniqueness<br/>and grain on each side"]
  C --> D["Normalization steps<br/>Reduce / Convert / Labels to fields"]
  D --> E["Join / Merge"]
  E --> F["Reconcile<br/>key sets + counts + per-key values"]
  F --> G{"Checks pass?"}
  G -- "No" --> H["Halt calculation;<br/>fix key, mode, schema, granularity"]
  H --> D
  G -- "Yes" --> I["Add field from calculation"]
  I --> J["Reconcile ratio/totals<br/>against source queries"]
  J --> K["Display options<br/>and save dashboard"]
```

### 12.2. Step 1 — Query Inspector

Record:

- Data source UID, refId A/B, interpolated query text after variables.
- Range vs. Instant query.
- From/to, timezone, step/min interval, sampling/rate window.
- Actual frame/series/row counts.
- Field names, types, labels, timestamps.
- Individual query errors (if any).

If Query B returns **403 Forbidden**, never conclude “B has no metrics” and fill `error_rate=0`.

### 12.3. Step 2 — Inspect → Data

View frame/table data. Depending on version, Inspector may display **transformed data** or provide toggles for raw vs. formatted views. Never assume every table in Inspect Data is the raw response.

If needed:

1. Temporarily disable relevant transformations to inspect upstream frames.
2. Re-enable one step at a time.
3. Record counts/keys/fields after each step.
4. Spot the first step introducing unexpected shifts.

### 12.4. Step 3 — Check Pre-Join Data Reduction

A **Reduce** can pick Last (not null) where:

- Metric A is fresh at 10:05.
- Metric B is stale from 09:50.

After Reduce, both have **one number**; joining produces a complete row with both A and B, yet the ratio pairs mismatched timestamps. Check **last sample timestamp**/freshness, not just row counts.

### 12.5. Step 4 — Enable Only Join/Merge

Temporarily remove downstream steps:

- Add field from calculation.
- Filter data by values.
- Organize fields.
- Display Value mappings.
- Sort/Limit/Top N if they alter the result set.

Verify the table immediately post-Join. Only once clean, re-add calculations and presentation.

### 12.6. Step 5 — Check a Known Key

Take `checkout-api` with source values:

```text
A: 120 req/s
B:   3 err/s
```

After joining, output must bind that exact key to those exact two numbers. If output pairs `120` with `8`, that is `payment-api`'s error rate misattributed, even if table-wide sums still look plausible.

### 12.7. Step 6 — Ensure Display Options Do Not Hide Bugs

A Field override can format `0.025` as **2.5%**, or a wrong Unit can turn `0.025` into **0.025%**. Reconcile **post-calculation raw values** and Units separately; never judge solely by threshold colors or legends.

---

## 13. Minimum Regression Test Suite

A compact test dataset catches most join defects. Automated tests are not mandatory in this module; you can test in staging with controlled data sources.

| ID | Scenario | What to Confirm |
| --- | --- | --- |
| T01 | Two tables with matching keys, same order | Exact value pairs |
| T02 | Reverse row order in B | Output invariant by key |
| T03 | Key present only in A | Inner drops / Outer keeps per contract |
| T04 | Key present only in B | Visible via Outer or audit |
| T05 | Null key | Never silently joins nulls falsely |
| T06 | Key type mismatch String vs. Number | Does not blindly equate differing formats |
| T07 | Same service across two regions | No cross-region joining |
| T08 | One side has duplicate key | Warning signal / do not trust sums |
| T09 | Both sides have duplicate keys | Detects N:M and row multiplication |
| T10 | Metric has true 0 value | Preserves 0; never equates with missing |
| T11 | Metric null or absent series | Never auto-displays Healthy |
| T12 | One data source query errors | Distinguishes error from empty result |
| T13 | Time keys offset by 30 seconds | No fake matches |
| T14 | Epoch seconds read as ms | Catches abnormal timestamps |
| T15 | Differing time ranges / rate windows | No cross-scope ratio calculation |
| T16 | Query returns a new service | Not filtered out by stale matchers |
| T17 | Variable All/multi-select | Keys/cardinality remain accurate |
| T18 | Stale metric source | Old snapshot not treated as current |
| T19 | Series hidden by legend/transform | Compare raw data against visualization |
| T20 | After importing dashboard JSON | Join schema and calculations still match |

### 13.1. Row-Order Reversal Test Is Essential

Data:

A:

| key | a |
| --- | ---: |
| alpha | 10 |
| beta | 20 |

B:

| key | b |
| --- | ---: |
| beta | 200 |
| alpha | 100 |

If the join is right:

| key | a | b |
| --- | ---: | ---: |
| alpha | 10 | 100 |
| beta | 20 | 200 |

**Source ordering must not affect mapping.** A transformation that merely places fields side by side can fail this check if rows align by position.

### 13.2. Simultaneous Loss and Duplication Test

A has `alpha,beta,gamma`; B has `alpha,beta,beta`. After a buggy join, output can still have three rows: `alpha, beta, beta`. `COUNT(*)=3` matches A, yet:

- `gamma` was lost.
- `beta` was duplicated.
- `COUNT(DISTINCT key)=2`, not 3.

This is why row count alone can never serve as proof.

### 13.3. Pre/Post Sum Test Must Respect Grain

When A and B are defined at one row/service, additive SUM checks work for 1:1 joins. When A consists of events/second samples over time, never SUM across all timestamps to infer total requests.

---

## 14. Spot Stale Data and Missing Telemetry Before Blaming Join Logic

A join can execute flawlessly on provided inputs while the dashboard still misstates current health.

### 14.1. Stale Metric

A Stat uses Last (not null) on data 30 minutes old. The table joins cleanly with inventory and shows low errors. **The defect is freshness**, not key matching.

Check:

- Timestamp of the newest sample.
- Scrape/target health.
- Query range, lookback, and refresh.
- Panel-specific Now delay or time shift?
- Differing backend ingestion lags?

### 14.2. Inventory Is the Expected Universe, Not Metric Listings

If the service list comes from `label_values(http_requests_total,service)` or an equivalent metric query, a service losing telemetry **drops out of both A and B**, so Joins never see it.

To detect missing services, pull expected services from a reliable deployment/service catalog or inventory rather than just the union of surviving metrics.

### 14.3. Missing Series ≠ Zero Errors

An error counter may only be initialized upon the first error. When no 5xx series exists, it could be:

- Zero errors and exporter has not emitted the series.
- Zero traffic.
- Exporter/collector failure.
- Mismatched labels.
- Samples outside the time range.

Only after verifying telemetry contracts and sufficient traffic should you decide whether absence renders as 0, null, or N/A.

### 14.4. No Data, Null, Zero, and Query Error

| State | Auto-Fill 0? | Reason |
| --- | --- | --- |
| Source returns numeric 0 | No fill needed | Zero was actually observed/computed |
| Join produces null from unmatched key | Usually no | No corresponding counterpart value |
| Query returns empty series | Not by default | Could be metric/filter/retention |
| Query 403/timeout | No | Data could not be verified |
| Stale data | No | Old value does not prove current state |
| Business contract defines missing=0 with independent completeness check | Possible, with notes | Requires proof and explicit policy |

---

## 15. Ensuring Metrics, Logs, and Traces Are Not Double-Counted

### 15.1. From Metrics to Logs

Suppose Prometheus reports `http_5xx_requests = 12` in 5 minutes, while Loki finds `18` error-level log lines in those 5 minutes. Never conclude either source is broken merely because 12 ≠ 18:

- One request can write multiple log lines.
- Some log errors are not HTTP 5xx responses.
- Some HTTP 5xx responses write no logs.
- Sampling, retries, async errors, and retention differ.
- Event time and ingest time can diverge.

Compare **identical counted objects** when measuring completeness—for example, unique request IDs under an instrumentation contract—rather than demanding raw counts match.

### 15.2. From Logs to Traces

One log line has `trace_id`, and Tempo has 20 spans in that trace. Joining log rows with tabulated spans on `trace_id` creates a 1:N relationship; **post-join log row counts risk inflating 20×**.

Valid checks:

- Count **distinct `trace_id`** across log rows when wanting referenced traces.
- Count **distinct `(trace_id,span_id)`** when wanting spans.
- Preserve **log event identity** when counting log events.
- Verify sampling: not every request has a trace in Tempo.
- Never turn these counts into HTTP error ratios across differing populations.

### 15.3. Data Links Instead of Joins When Goal Is Drill-Down

When the goal is “from an error log, open the corresponding trace”:

1. Keep `trace_id` as String; never Convert Number.
2. Build a data link from the relevant row/field to Tempo or Explore.
3. Pass valid time range, tenant, and data source.
4. Confirm the trace ID comes from the **clicked row**.
5. If search finds no trace, check sampling, ingestion, retention, and permissions.

A data link is semantically cleaner than an N:M join table whenever span-level calculations are unnecessary.

---

## 16. Case Study 1 — SLO Dashboard Hides a Service

### 16.1. Symptom

An SLO Table shows only `checkout-api` and `payment-api`. Operations expects `catalog-api` too.

Query A returns requests/s for all three; Query B returns error rates only for the first two. The dashboard uses Inner join.

### 16.2. Evidence-Based Investigation

1. Record time range and selectors for A and B.
2. Inspect raw Query A: **3 services**.
3. Inspect raw Query B: **2 services**.
4. Check Join mode: **Inner** on service.
5. Reconcile output: **2 services**, equal to intersection.
6. Conclusion: **`catalog-api` was dropped by the join mode**, with no evidence the service stopped running.
7. Investigate why B lacked it: no errors metric, missing scrapes, query label filter, or ingestion.

### 16.3. Goal-Driven Remediation

If the dashboard must list every service:

- Use a well-sourced expected-service inventory.
- Pick a join mode retaining unmatched keys per capabilities, or a backend LEFT JOIN.
- Display meaningful nulls distinct from a 0 error ratio.
- Add a completeness/freshness panel.
- Deliberately test with a service missing metrics.

If the dashboard only wants services having both metrics, Inner may remain, provided title/description are updated so they do not claim “all production services.”

---

## 17. Case Study 2 — HTTP Request Total Jumps After Join

### 17.1. Symptom

Prometheus reports `checkout-api` request rate as **100 req/s**. The post-join dashboard table reports **300 req/s**. Neither deploys nor traffic spikes occurred.

### 17.2. Detecting Duplication

Query A returns two pods at 40 and 60 req/s. Query B returns three HTTP status codes at 1, 2, and 3 err/s. Joining on `service` creates an N:M relationship.

Comparison:

| Quantity | Source | After SQL-Style N:M Join |
| --- | ---: | ---: |
| Request rate | 100 | 300 |
| Error rate | 6 | 12 |
| True error ratio | 6% | Distorted to 4% if taking 12/300 |

### 17.3. Remediation

1. Temporarily remove calculations and inspect rows right after Join.
2. Check uniqueness on `service` in both sources.
3. Aggregate A by service: `40+60=100`.
4. Aggregate B by service: `1+2+3=6`.
5. Re-join at one row/service.
6. Verify invariants: requests 100, errors 6.
7. Compute 6% ratio and cross-check against independent PromQL.

### 17.4. Lesson

**You cannot fix join defects by tweaking Units, Decimals, or Thresholds.** Fix grain/keys or move calculations down to the source.

---

## 18. Case Study 3 — Time-Joined Error Table Has Zero Points

### 18.1. Context

Prometheus request metrics evaluate every minute at `:00` seconds. Another data source evaluates at `:30` seconds. Both A and B return 60 points, yet Inner join on Time yields nearly 0 rows.

### 18.2. Diagnosis

- Inspect raw timestamps of A and B.
- Verify timezone and Time type.
- Check step/min interval, Range vs. Instant, rate windows.
- Compare evaluation timestamps against event timestamps.
- Check for epoch seconds misread as milliseconds.
- Do not add fill 0 hastily just to draw lines.

### 18.3. Resolution

If both metrics track HTTP requests in the same backend, consider computing the ratio in PromQL with matching labels and windows. Across independent backends, define a grounded **bucket alignment/resampling policy** or display two separate series; never join by row position.

### 18.4. Lesson

**Two sets of 60 points do not form 60 valid pairs when timestamps differ.** Pre-join row counts do not guarantee time alignment.

---

## 19. Case Study 4 — Loki Logs Multiply When Joined with Spans

### 19.1. Context

A log table has 5 error events, two of which share one trace ID. A spans table contains 12 spans for that trace. The author joined on `trace_id` and used `COUNT(*)` on the result to report “error count.”

### 19.2. Risk

Log events sharing that trace multiply by the span count. Post-join `COUNT(*)` counts **log×span pairs** (in SQL-equivalent join semantics), no longer log events.

### 19.3. Verification

1. Count original events by event ID / row identity.
2. Count original spans by `(trace_id,span_id)`.
3. Count post-join output rows.
4. Compare distinct event counts before and after.
5. If investigation is the sole goal, replace the join with a Data link.
6. If a trace-level summary is needed, aggregate spans to one row/trace with explicit definitions before joining.

### 19.4. Lesson

**Sharing a trace ID does not make logs and spans the same counted entity.**

---

## 20. Case Study 5 — Wrong Conclusion Despite Matching Pre-/Post-Join Totals

### 20.1. Source Data

A has 3 services:

| service | requests |
| --- | ---: |
| alpha | 10 |
| beta | 20 |
| gamma | 30 |

Total A = **60**.

After a series of transformations, the final Table shows:

| service | requests |
| --- | ---: |
| alpha | 10 |
| beta | 20 |
| beta | 30 |

Post-transform total = **60**, row count still = **3**.

### 20.2. Which Checks Failed?

- Pre/post total: false PASS.
- Row count: false PASS.
- Distinct keys: **2 vs. 3** → FAIL.
- Key set: missing `gamma`, duplicate `beta` → FAIL.
- Per-key values: `beta` has two values, violating the one-row-per-service contract → FAIL.

### 20.3. Conclusion

**A sum invariant is only one verification layer.** To catch simultaneous drops and duplicates, check key sets, multiplicity, and per-key values.

---

## 21. Normalize Measurements Before Signing Off on Calculated Tables

### 21.1. Requests/s Differs from Requests

`rate(http_requests_total[5m])` returns requests/second; `increase(http_requests_total[5m])` returns estimated growth over a 5-minute window. Never join and add them as matching units.

### 21.2. Is Error Ratio a Fraction or a Percent?

If `errors_per_second=3` and `requests_per_second=120`:

\[
\text{error ratio}=3/120=0.025=2.5\%
\]

In Grafana:

- Raw `0.025` → Unit **Percent (0.0–1.0)**.
- Raw `2.5` after multiplying by `100` → Unit **Percent (0–100)**.

Wrong Units make accurate post-join calculations **look broken**, or conversely disguise absurd values.

### 21.3. Same Service Name, Different Environment

`checkout-api` in prod and staging are **two distinct scoped entities**, even with identical service names. If Query A uses `environment=prod` and B accidentally queries staging, joining on service still succeeds while producing nonsense ratios.

Always verify query selectors after variable interpolation in Query inspector.

### 21.4. Missing B and Ratio Calculations

If A has 120 requests while B lacks an error series:

- Do not conclude errors = 0.
- Check whether the exporter initializes error counters at 0.
- Check `up` and telemetry completeness.
- If business policy permits a conditional fallback, document the conditions so missing data is never hidden.

---

## 22. Tiered Validation Suite

### 22.1. Tier 1 — Schema

- Expected field names exist with valid types.
- No unexpected null keys outside policy.
- Values and units follow clear contracts.
- Queries A/B returned no errors.
- Time range and selectors match intent.

**If failed:** Do not proceed with the join.

### 22.2. Tier 2 — Key Integrity

- Keys match intended grain.
- No unintended duplicates.
- Unmatched key sets are known.
- No cross-environment/region/time joining.

**If failed:** Stop; fix keys/aggregation first.

### 22.3. Tier 3 — Cardinality

- Output row count matches join mode and intended relation.
- No 1:N / N:M inflation corrupting counts.
- Tested duplicate and missing keys.

**If failed:** Do not trust any post-join sum or ratio.

### 22.4. Tier 4 — Numeric Integrity

- Per-key values are preserved accurately.
- Additive totals are conserved wherever the join is meant to preserve them.
- No invalid summing of p95, distinct counts, or averages.
- Ratios use valid denominators and units.

**If failed:** Fix calculations, scope, or null handling.

### 22.5. Tier 5 — Observability and Presentation

- Timestamp freshness verified.
- No data distinguished from zero, null, stale, and error.
- Legends/filters/field overrides do not hide critical columns.
- Panel title/description document key set and join mode.
- Data links pass service, trace ID, and time accurately.
- Source access permissions verified.

**If failed:** Dashboard is not operationally ready even if the join runs technically.

---

## 23. Designing a Trustworthy Reconciliation Table

Instead of showing only a bare final table, an audit panel can include columns:

| service | in_requests | in_errors | requests/s | errors/s | ratio | validation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| checkout-api | yes | yes | 120 | 3 | 2.5% | MATCHED |
| payment-api | yes | yes | 80 | 8 | 10% | MATCHED |
| catalog-api | yes | no | 30 | null | N/A | MISSING_ERRORS |
| legacy-api | no | yes | null | 1 | N/A | MISSING_REQUESTS |

**Columns `in_requests/in_errors` are conceptual representations**, not auto-generated by any arbitrary Grafana transformation. They require appropriate query/backend logic or data calculations.

### 23.1. Missing Values Must Remain Visible

Never map null to “Healthy.” Painting missing metrics green makes operations teams overlook lost telemetry.

Consider statuses:

- MATCHED.
- ONLY_A.
- ONLY_B.
- DUPLICATE_KEY.
- STALE.
- QUERY_ERROR.
- INVALID_UNIT/TIME.

Not every status can be inferred from a join alone. Query errors and freshness require additional signals.

### 23.2. Reconciling Against Inventory

To know **all expected services**, include an inventory or deployment metadata source. Tables relying solely on live metrics miss any service that lost both requests and errors, regardless of Inner or Outer join between two metric sets.

### 23.3. Split Across Multiple Panels When One Table Gets Too Complex

A clean layout:

- **Panel A:** Requests and Errors (time series) by service.
- **Panel B:** Error ratio with explicit null/No Data policy.
- **Panel C:** Inventory vs. metric presence.
- **Panel D:** Key/cardinality reconciliation table for debugging.
- **Panel E:** Log/trace links for targeted incidents.

Never cram every signal, owner, log, and span into a single Table when cardinality and permissions become unmanageable.

---

## 24. Guided Hands-On Labs

### Lab 1 — Verifying a 1:1 Join

**Inputs:**

A: `alpha→10`, `beta→20`.  
B: `beta→200`, `alpha→100`.

**Tasks:**

1. Identify the key.
2. Reverse B's order.
3. Apply Join by field on key.
4. Confirm `alpha` pairs with 100 and `beta` pairs with 200.
5. Compare row count and distinct-key count.
6. Compute `b/a` and verify by hand: `alpha=10`, `beta=10`.

**Passing criterion:** Independent of source row order; exactly one row per key.

### Lab 2 — Detecting Unmatched Keys

**Inputs:** Section 2's three-service A/B dataset plus `legacy-api`.

**Tasks:**

1. Compute intersection and union of both key sets.
2. Test Inner join.
3. Test Outer tabular if supported by version.
4. Note keys dropped under each mode.
5. Compare `SUM(request_rate)` / `SUM(error_rate)` within proper scope.
6. Explain why `catalog` null does not automatically mean 0%.

**Passing criterion:** Accurately reports **`catalog` only in A, `legacy` only in B**, without blaming backend outages prematurely without evidence.

### Lab 3 — Detecting N:M Fanout

**Inputs:** Two pods with requests 40+60, three status error rows 1+2+3.

**Tasks:**

1. Write down each source's grain.
2. Identify that `service` is non-unique.
3. Predict maximum pairs in a SQL-style join: 6.
4. Observe actual transformation output in live Grafana without guessing.
5. Compare totals against sources.
6. Aggregate each side to service and re-join.
7. Confirm the true ratio is 6%.

**Passing criterion:** Never treats 300 req/s as real traffic merely because the Table has six rows.

### Lab 4 — Checking Time Alignment

**Inputs:** A with timestamps at `:00` seconds, B with timestamps at `:30` seconds.

**Tasks:**

1. Test joining on Time.
2. Check row counts and nulls.
3. Record step, range window, and timezone of both queries.
4. Propose a common bucket policy or backend computation.
5. Never arbitrarily fill 0.

**Passing criterion:** Explains why nearby timestamps do not automatically form valid pairs.

### Lab 5 — SQL Composite Keys

**Inputs:** Buckets by `(environment,service,region,bucket_start)`.

**Tasks:**

1. Join solely on `service` and observe row count.
2. Join on the complete composite key.
3. Check uniqueness on both sides.
4. Reconcile sums of additive fields.
5. Test B missing one bucket.
6. Preserve null meaning no matching data.

**Passing criterion:** Never joins production with staging or bucket 10:00 with 10:05.

### Lab 6 — Logs and Tempo

**Inputs:** A log event with `trace_id`, and a trace containing many spans.

**Tasks:**

1. Count log events prior to joining.
2. Predict row-multiplication risk after joining on `trace_id`.
3. Keep `trace_id` as String.
4. Test a Data link opening Tempo instead of a full join.
5. Verify the link matches the row, time range, and tenant.
6. Explain how sampling/retention can cause traces not to be found.

**Passing criterion:** Does not treat a span as a request/log event and does not multiply errors by span count.

---

## 25. Common Join Defect Diagnostic Table

| Symptom | Possible Cause | Evidence to Collect | Remediation |
| --- | --- | --- | --- |
| A service vanishes | Inner join dropped unmatched key | Key sets of A/B/output | Switch mode or build proper coverage design |
| Totals double | Duplicate key on counterpart side | `COUNT` per key, pre/post sums | Aggregate / use complete keys |
| Totals hold yet wrong services shown | Misaligned rows or simultaneous drop+duplicate | Key sets, per-key values | Join on true keys |
| Abnormal ratio | Numerator/denominator differ in grain | Labels, windows, units | Align populations |
| Table filled with nulls | Outer join with unmatched/offset timestamps | Query response, keys, Time | Investigate missing/alignment |
| Zero rows after Time join | Time step/offset mismatch | Sample timestamps | Justified alignment or split panels |
| Service lost scrapes yet table reads “Healthy” | Null→0, fallback, or dynamic inventory | Scrape health, raw series | Separate telemetry coverage |
| Staging metrics joined onto prod | Key lacks `environment` | Query selectors and scope | Add `environment` to key/filters |
| SQL join multiplies rows when status added | `service` not unique | `GROUP BY key HAVING COUNT>1` | Aggregate or use composite key |
| Query errors 403 yet cell shows 0 | Query error treated as missing/zero | Inspector error | Fix permissions per policy |
| Tempo link opens wrong trace | Trace ID pulled from wrong row or altered | Row data, link preview | Keep String ID, pass exact context |
| Log lines exceed requests | Differing observation units | Event/request IDs, sampling | Never divide directly |
| One source lags behind the other | Late ingestion/retention | Event time vs. ingest time | Use consistent range or delay |
| Grafana import breaks join | Alias/refId/transform schema changed | JSON diff, Inspect Data | Update and test in staging |
| Changing variables multiplies rows | All/multi widens grain | Key count, query labels | Preserve grain, aggregate properly |
| `Value` field used as key | Generic name hiding different meanings | Schema/aliases | Rename fields, choose real key |
| SUM p95 across regions | Quantiles are not additive | Metric definition | Aggregate histograms/valid algorithm |
| `COUNT distinct` not conserved | Entities span multiple partitions | Global ID set | Never sum distinct counts |
| Table shows only Top 10 | Filter/Limit after Join | Transform chain | Title “Top 10,” add detail link |
| Values missing because column hidden | Organize/Filter field | Raw vs. transformed data | Check visibility before assuming missing |

---

## 26. Self-Check Questions

### Question 1 — Intersection and Union

A has `checkout,payment,catalog`; B has `checkout,payment,legacy`.

**Ask:** How many keys are in the intersection vs. union? What do Inner and Outer retain respectively?

### Question 2 — Sum Check

Source A totals 230 req/s. After Inner join, only 200 req/s remains.

**Ask:** Is this a Grafana bug? What should you inspect?

### Question 3 — Null

Catalog-api has `request_rate=30` with no `error_rate` row.

**Ask:** Can you compute `error ratio = 0%`?

### Question 4 — Row-Order Reversal

Both queries have two rows, yet B returns services in reverse order from A.

**Ask:** How do you catch a positional join?

### Question 5 — N:M

A has two rows by pod, B has three rows by status, both for the same service.

**Ask:** How many pairs can a SQL-style join on `service` generate? Why is post-join `SUM` dangerous?

### Question 6 — Wrong Ratio

A totals 100 req/s, B totals 6 err/s. A join inflates them to A=300, B=12.

**Ask:** What are the post-join ratio and the true ratio?

### Question 7 — Multi-Field Key

A service spans two regions and two environments.

**Ask:** Is joining solely on `service` sufficient? What must be added?

### Question 8 — Null Keys

Table A has two rows with `service=NULL`.

**Ask:** Do they represent the same service? Should they automatically match each other?

### Question 9 — Time Mismatch

A evaluates at 10:00:00, B at 10:00:30.

**Ask:** Should you inner join on Time and fill unmatched nulls with 0?

### Question 10 — Rate Window

A uses `rate(...[5m])`, B uses `rate(...[1m])`.

**Ask:** Is joining on the same Time enough to compute an equivalent ratio?

### Question 11 — Distinct Count

A has 3 rows; output also has 3 rows, yet `gamma` is gone and `beta` repeats.

**Ask:** Why is row count insufficient? What minimum checks are needed?

### Question 12 — Percent

Checkout has 3 errors/s out of 120 requests/s.

**Ask:** What are the fraction, percentage, and appropriate Grafana Unit?

### Question 13 — Empty Series

A service's error HTTP counter has never been initialized when errors are 0.

**Ask:** Does B lacking a series automatically mean B returned 0?

### Question 14 — PromQL Labels

Numerator uses `sum by(service,status)`, denominator uses `sum by(service)`.

**Ask:** Can you automatically expect vector matching to produce an accurate per-service ratio?

### Question 15 — Inventory

A service stops being scraped and disappears from both Queries A and B.

**Ask:** Will an Outer join between A and B detect that service? What source must be added?

### Question 16 — Logs

Loki has 20 timeout log lines, Prometheus has 100 HTTP requests.

**Ask:** Can you call 20/100 a 20% timeout request rate?

### Question 17 — Traces

A log row references a trace containing 12 spans.

**Ask:** What is the risk of joining the log with all spans on `trace_id`?

### Question 18 — Data Freshness

A is fresh at 10:05, B is stale at 09:50, and Reduce takes Last (not null) on both.

**Ask:** Why can the join succeed yet produce a wrong ratio?

### Question 19 — Unit

A is requests/s, B is total request increase over 5 minutes.

**Ask:** Can both values be summed or divided directly for an error ratio?

### Question 20 — Quantile

Two regions have p95s of 200 ms and 900 ms.

**Ask:** Can you average the two numbers and call it service-wide p95?

### Question 21 — Provisioning

After importing dashboard JSON, SQL changed alias `service` to `app`.

**Ask:** What verification steps are needed before publishing the table?

### Question 22 — SQL CHECK

An errors table holds three rows with `service=checkout-api`, each for a different `status`.

**Ask:** What does `GROUP BY service HAVING COUNT(*)>1` tell you? Does it necessarily mean source data is wrong?

### Question 23 — Valid Inner Join, Wrong Fit

A dashboard needs only “services with both request and error metrics.” One service lacks error metrics and gets dropped by Inner join.

**Ask:** What title/description is more transparent than “All services health”?

### Question 24 — Evidence for Conclusions

A dashboard drops from 20 rows to 12 after Merge, while Query inspector shows neither A nor B errored.

**Ask:** Can you conclude Merge caused erroneous data loss? What is the next step?

---

## 27. Reference Answers

1. Intersection **2**: checkout, payment. Union **4**: checkout, payment, catalog, legacy. Inner keeps intersection; full-style Outer keeps union per verified semantics.
2. Not necessarily a bug: Inner drops unmatched keys. Compare `K_A∩K_B`, identify which service holds the 30 req/s, and decide whether panel goals permit omitting it.
3. **Do not auto-compute 0%.** Null means no matching value. Check counter initialization, scrapes/labels, and missing-data policy.
4. Reverse B's row order and confirm **key pairings** still hold. Positional joins easily misassign rows.
5. Can yield **6 pairs** in a SQL N:M model. Every numeric field can repeat multiple times, corrupting `SUM`.
6. Post-join `12/300 = 0.04 = 4%`; true `6/100 = 0.06 = 6%`.
7. Insufficient. The key must reflect **environment + service + region**, plus Time/bucket if entities span multiple timestamps.
8. Insufficient identity. Null is not a shared service; fix the key or enforce an explicit policy rather than joining arbitrarily.
9. No. Timestamps do not match, and filling 0 distorts ratios. Align step/window or compute at the source.
10. Insufficient. Differing measurement windows skew ratios across periods. Align scopes first.
11. Row counts and SUMs can match by coincidence. Check **distinct keys, key set differences, duplicate counts, and per-key values**.
12. `3/120 = 0.025 = 2.5%`. Raw fraction `0.025` uses **Percent (0.0–1.0)**.
13. No. Absent series differs from 0; verify contracts and health checks before adding fallbacks.
14. No. Both sides differ in grain/labels; aggregate both to `sum by(service)` or define valid vector matching, checking missing data.
15. No, because the key is absent from both A and B and thus absent from their union. You need **inventory/expected services**.
16. No. One request can emit multiple log lines or zero; sampling/drops and filters differ.
17. One event can multiply by the span count; post-join `COUNT` on logs no longer reflects source logs. Use data links for drill-down.
18. Both values come from different times; key-based joins do not verify freshness. Check sample timestamps and age policies.
19. Not directly: requests/s and 5-minute count have different units. Normalize measurements/windows and define numerator/denominator cleanly.
20. No. p95 is non-additive; use histograms/valid distribution aggregation rather than averaging p95s.
21. Compare raw field names/types, fix join matchers/aliases, check key sets, row counts, nulls, per-key values, and validate in staging.
22. Indicates `service` is **not unique**. Not necessarily wrong: the table's grain is `(service,status)`. To get one row/service, aggregate per policy.
23. Example: **“Services with both request and error metrics”**; note that unmatched services are excluded and a separate coverage panel exists.
24. Insufficient evidence. Merge may be validly combining shared fields, or rows dropped in an earlier transform/filter. Compare key sets, shared fields, uniqueness, counts, and step-by-step outputs.

---

## 28. Pre-Save Checklist for Dashboards with Joined Data

- [ ] Documented **join objective** and grain of every query.
- [ ] Identified **keys** sufficient to separate environment, service, region, instance, and Time when needed.
- [ ] Verified **field types**, aliases, labels, and timestamp formats prior to Join/Merge.
- [ ] Counted rows/series and **distinct keys** for each input.
- [ ] Checked for duplicate keys and understood 1:1, 1:N, N:1, or N:M cardinality.
- [ ] Compared **matched, only-A, and only-B** key sets.
- [ ] Selected Inner/Outer based on the **business question**, not UI convenience.
- [ ] If inventory retention is required, included a trustworthy **expected services** source.
- [ ] Tested reversing row order in one input to catch positional joins.
- [ ] Tested missing keys and duplicate keys on both sides.
- [ ] Reconciled **per-key values**, not merely `SUM`/`COUNT`.
- [ ] Checked additive totals **within the exact scope the join must preserve**.
- [ ] Never arbitrarily SUM/AVG p95, distinct counts, or non-additive metrics.
- [ ] Never treated log lines or spans as request counts without a proven mapping.
- [ ] Ratio numerator and denominator share scope, window, labels, and units.
- [ ] Null/missing separated from zero; never used No value “Healthy” to conceal missing sources.
- [ ] Query errors/403/timeouts handled distinctly from empty results.
- [ ] Time fields have valid timezones, epoch units, and step/bucket alignment.
- [ ] Checked late-arriving data, sample freshness, and Range/Instant modes.
- [ ] Inspected raw responses via Query inspector/Explore.
- [ ] Compared data frames **before and after each transformation**.
- [ ] Added calculations, thresholds, and Display names only after Joining.
- [ ] Verified joins do not mix environment/region when variables change.
- [ ] Verified matchers do not silently fail when sources emit new fields/aliases.
- [ ] Data links to Loki/Tempo pass accurate service, trace ID, and time range.
- [ ] Data source/tenant permissions enforced independently; transformations are not security boundaries.
- [ ] Dashboard title/description document subsets, join semantics, and missing-data policy.
- [ ] Regression-tested in staging before deploying provisioning JSON.
- [ ] Incident conclusions record **source evidence, join logic, and reconciled figures**.

---

## 29. Summary and References

To prevent data loss or double-counting after joining multiple tables or series in Grafana, verify **exactly four things**:

1. **Right entity:** Do join keys genuinely identify the same service, environment, region, time bucket, request, or trace?
2. **Right count:** Does the post-join key set fit the mode and goal? Are there duplicates, unmatched keys, or N:M row multiplication?
3. **Right values:** Are per-key values and required additive totals preserved? Are ratios, p95s, and distinct counts computed under valid definitions?
4. **Right context:** Are time range/step/window, data freshness, nulls, No data, query errors, and access permissions properly separated?

A panel with multiple columns, clean colors, and no error messages **is not proof of valid data**. Walk from **source queries → data frames → keys/grain → join → reconcile counts/sets/totals → calculation → visualization**. When you cannot prove a combined table across metrics, logs, and traces shares the same grain, prefer separate panels and **data links** to preserve investigative clarity.

Official documentation for version-specific reference and related systems:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field)
- [Grafana — Merge series/tables](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#merge-series-tables)
- [Grafana — Join by labels](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-labels)
- [Grafana — Concatenate fields](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#concatenate-fields)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — Table expressions and joins](https://www.postgresql.org/docs/current/queries-table-expressions.html)

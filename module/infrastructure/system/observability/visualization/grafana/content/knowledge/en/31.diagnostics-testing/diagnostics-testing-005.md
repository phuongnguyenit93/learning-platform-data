# Diagnosing Missing Series or Row Multiplication After Joins

## 1. Why Can a Panel Be Wrong After a Join?

In the **Diagnostics and Testing** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Application dashboards frequently combine multiple queries: request rate from Prometheus, service metadata from SQL/Infinity datasources, logs from Loki, or status data from an inventory table. When results are joined in Grafana, two deceptive errors commonly appear:

- **Missing series/rows:** data exists in one query yet disappears after the join or only appears for part of the time window.
- **Row multiplication:** a single row from Query A appears multiple times after joining with Query B, misleading viewers into thinking there are more services, requests, or events than actually exist.

A join can execute without errors yet still be wrong semantically. An inner join can silently drop services lacking metadata. Joining by `service` while omitting `environment` can merge staging with production. Joining one metrics row against two owner records can double that row. Conversely, joining on exact timestamps when two sources sample seconds apart can wipe out every row.

**Lesson goal:** determine whether the error originates in source data, PromQL/LogQL/SQL, data frame types, join keys, or transformation settings; then fix it at the right layer and prove post-fix row/series counts match known values.

After this lesson, learners can:

1. Distinguish time series, data frames, rows, fields, labels, and join keys in Grafana.
2. Recognize No Data, null, zero, stale samples, and filtered-out series.
3. Explain why one-to-many or many-to-many joins multiply rows.
4. Choose complete, unique, and type-matched join keys.
5. Inspect inner/outer joins and transformation ordering.
6. Use PromQL aggregations and vector matching to preserve proper cardinality.
7. Use SQL or upstream data models to normalize dimension records.
8. Reconcile raw queries, intermediate transformation outputs, and final outputs.
9. Design test cases for missing keys, duplicate keys, time mismatches, and multi-environment isolation.
10. Document evidence before accepting a dashboard.

## 2. Core Concepts to Align On

### 2.1. A Time Series Is Not an Arbitrary Row

In Prometheus, a time series is uniquely identified by its metric name and complete label set. For example:

~~~text
http_requests_total{
  service="checkout",
  environment="staging",
  instance="checkout-7d8c",
  code="500"
}
~~~

This series is distinct from one with `environment="production"`, a different `instance`, or a different `code`. When a query aggregates away a label, multiple input series collapse into one group keyed by the remaining labels.

Grafana receives query results as **data frames** containing fields, values, and metadata. A frame may hold `Time`, `service`, `environment`, and `Value` columns, or represent time series in wide/long format depending on datasource, query mode, and version. Always inspect actual output in panel inspector/Explore rather than assuming every query returns an identical table.

### 2.2. Distinguishing Series, Rows, and Datapoints

| Concept | Example | Question |
| --- | --- | --- |
| Time series | `service="checkout", env="staging"` | Which label set identifies one series? |
| Data frame | Frame with fields `Time`, `service`, `Value` | What data structure is Grafana receiving? |
| Row | One record at a given timestamp/service | How many records exist after the join? |
| Field | `service`, `error_ratio`, `owner` | Which column/attribute is used? |
| Join key | `service` + `environment` | Which key joins the two sources? |
| Datapoint | Value at one evaluation time | How many points does a series hold over the range? |

When someone says "a series disappeared," clarify whether they mean a Prometheus label set, a table row, a line in a Time series panel, or a post-transformation frame. Each layer can behave differently.

### 2.3. No Data, Null, Zero, and Stale Are Four Distinct States

- **Zero:** query returns a valid numeric 0—for example, active request traffic with zero 5xx responses.
- **No Data / empty vector:** query returns no matching series or rows.
- **Null / missing field:** a row exists, yet the field from the joined side has no value.
- **Stale / old value:** panel displays an outdated sample, or a reducer like Last not null keeps the last available value even though the source stopped updating.

Never convert all of these into 0 to make a dashboard look "clean." If a scrape target goes down and No Data is mapped to 0, responders may mistakenly believe the service is healthy.

### 2.4. Why Can a Join Multiply Rows?

A join on key `k` pairs every matching row on both sides. If A has `nA(k)` rows and B has `nB(k)` rows for key `k`, the join produces:

\[
n_{\text{output}}(k)=n_A(k)\times n_B(k)
\]

If A has 1 `checkout` row and B has 2 `checkout` rows, output has 2 `checkout` rows. If each side has 3 rows for the same key, the join produces 9 rows. This is normal relational join behavior, not Grafana randomly duplicating data.

## 3. Identifying Symptoms Before Editing

| Symptom | Common Sign | First Place to Check |
| --- | --- | --- |
| A service vanishes after join | Present in Query A, missing in output | Join type, key values, and Query B |
| Only services with metadata remain | Inner join drops unmatched keys | Test outer join and check metadata coverage |
| Row count doubles or multiplies | One key appears across multiple output rows | Count duplicate keys in both A and B |
| Metric values repeat | Identical `Value` repeated across owners/teams | Check for one-to-many join |
| Staging merges with production | Same service name across environments | Add `environment` to join key |
| Time series breaks after join | Mismatched timestamps or missing samples | Time series join type, step, and alignment |
| Only a single timestamp remains | Instant query joined with range query or reducer | Check query mode and frame shape |
| Join produces null in metadata columns | Key has no match in B | Whitespace, casing, type, missing dimension |
| Post-join sum exceeds pre-join sum | Multiple B records per A key | Cardinality and uniqueness |
| Panel accurate in Explore, wrong in dashboard | Different variables, transformations, or query options | Query Inspector and transformation order |

Do not start by tweaking colors, thresholds, or reducers. First pinpoint which output diverged: raw query, input frame, or final frame.

## 4. Isolation Workflow: From Source to Final Output

### 4.1. Run Each Query Independently

In the broken panel:

1. Open **Edit** and record queries/refIds, datasource UIDs, and query modes.
2. Run Query A alone; check series/rows, labels, fields, timestamps, and counts.
3. Run Query B alone; check whether keys exist, duplicate, or belong to the right environment.
4. Temporarily disable transformations or use a test panel to inspect raw frames.
5. Record row/series counts for each source before joining.
6. Re-enable transformations one at a time and record counts after each step.

If Query A already lacks series before the join, the fault lies in selectors, instrumentation, scraping, or time range—not the join. If A and B are individually right yet the combined output is wrong, focus on join keys, join type, frame shape, and transformation order.

### 4.2. Using Query Inspector and Panel Inspector

In Grafana, Query Inspector / Inspect data (menu names vary by version) shows the final query after variable/macro interpolation, datasource, time range, step, response, and errors. Panel inspector can show frames before or after transformations depending on version.

Notes:

- Query Inspector verifies datasource requests/responses; not every version displays full outputs of every intermediate transformation.
- Data frame inspector / Inspect data reveals fields and rows; if the UI cannot show intermediate steps, create a panel copy and enable one transformation at a time.
- Capture or record raw queries and frame counts before and after joining instead of relying solely on visual charts.

### 4.3. Build a Small Verification Table

Before editing the dashboard, record a table like:

| Step | Row / Series Count | Key Fields | Duplicate Keys? | Notes |
| --- | ---: | --- | --- | --- |
| Query A raw | 3 | service, environment | No | Matches expectation |
| Query B raw | 4 | service, environment | Yes | `checkout` appears twice |
| Join output | 4 | service, environment, owner | Yes | `checkout` multiplied |
| After filter | 3 | service, environment, owner | No | Valid only if filter encodes a real rule |

Never remove duplicates using "Remove duplicates" before knowing which record is valid. Dropping rows blindly can mask upstream errors or discard valid metadata.

## 5. Choosing Accurate Join Keys

### 5.1. Keys Must Uniquely Identify Scope

Suppose two sources contain:

- Query A: `service`, `environment`, `region`, `time`, `error_ratio`.
- Query B: `service`, `environment`, `owner`, `team`.

If `checkout` exists in both staging and production, joining solely on `service` attaches cross-environment metadata/owners. The minimal key should be `service + environment`; if metadata varies by region, add `region`.

| Key Used | Risk |
| --- | --- |
| `service` | Can mix environments, tenants, or regions |
| `service + environment` | Valid if metadata is unique per pair |
| `service + environment + region` | Needed when ownership/config varies by region |
| `service + environment + time` | Valid only when both sources align timestamps; exact timestamps can drop matches |
| `service + owner` | Wrong if owner is lookup metadata rather than a metric identifier |

### 5.2. Check Type, Casing, and Whitespace

Visually similar keys can fail to match:

- `"checkout"` differs from `"Checkout"` under case-sensitive matching.
- `"staging"` differs from `"staging "` due to trailing whitespace.
- Numeric `42` differs from string `"42"` depending on datasource/frame conversion.
- `service_name` differs from `service`; explicit aliasing/renaming is required.
- Null/empty strings do not automatically equal valid keys.

Normalize keys in the datasource/query where feasible, such as SQL `TRIM(LOWER(service)) AS service`. Do not alter keys arbitrarily if casing or spacing is a meaningful part of the identifier.

### 5.3. Each Key Must Satisfy Join Uniqueness

If each service/environment should have at most one owner record, Query B must satisfy:

\[
\forall k,\quad n_B(k)\leq1
\]

If Query B legitimately holds multiple records across time or teams, the actual model is one-to-many. Define an explicit goal: one primary owner, one row per team, or one record per effective time window. You cannot force one-to-one by hiding rows without defining a business rule.

### 5.4. Count Duplicate Keys in SQL

For a dimension table:

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS rows_per_key
FROM service_catalog
GROUP BY service, environment
HAVING COUNT(*) > 1
ORDER BY rows_per_key DESC;
~~~

This query finds duplicate keys. If the table tracks versions or effective dates, duplicates may be intentional; filter for current records or apply temporal logic rather than deleting rows randomly.

## 6. Understanding Join Types and Transformation Order

### 6.1. Inner Join

An inner join retains only keys matching on both sides. If Query A has `checkout`, `inventory`, and `payment` while Query B has only `checkout` and `payment`, `inventory` vanishes. That follows inner join semantics accurately, yet violates dashboard intent if all metrics must stay visible.

Use inner join only when you intend to display entities present across every source and dropping unmatched entities is deliberate.

### 6.2. Outer Join

An outer join retains rows missing a match on one side and fills missing fields with null, depending on join mode, frame structure, and Grafana version. Some UI options distinguish tabular outer joins from time-series outer joins. Read exact option names and semantics in your running Grafana version.

Outer joins expose coverage gaps, yet **never manufacture zeros**. `inventory` may stay with `owner=null`. If a business rule defines no-errors as 0%, generate zero explicitly in the query/metric rather than replacing all nulls.

### 6.3. Join by Field and Time-Series Alignment

**Join by field** merges data frames on selected fields. For tabular data, joining on identity keys is straightforward. For time series, verify whether you are joining on `Time` and whether evaluation timestamps align.

Some UI versions/variants allow selecting only **one field** as the join field. If a business key spans multiple components like `service + environment`, never pick `service` alone and hope Grafana infers `environment`. Build a shared composite key in both sources (e.g., `service_env_key` from normalized values using collision-safe delimiters/encoding), or perform the multi-column join in SQL/upstream. If your UI version supports multiple join fields, select every key field explicitly and verify output.

Two queries covering the same 1-hour range with different steps produce non-matching timestamps. Exact-match joining on `Time` drops unaligned points. If you need to join metrics per service on a shared evaluation grid, align range/step or resample/align intentionally.

Never join on timestamp merely because both tables contain a `Time` column; inspect timestamp resolution and meaning first.

### 6.4. Join, Merge, and Related Transformations

Grafana offers related transformations such as Join by field, Merge series/tables, Labels to fields, Organize fields, Filter fields by name, Reduce, and Group by. Exact names and UI options vary by version.

- **Join by field:** combines frames using selected key fields.
- **Merge series/tables:** combines compatible frames/series per transformation semantics; not a substitute for general relational joins.
- **Labels to fields:** promotes labels to fields, altering frame shape and cardinality.
- **Group by / Reduce:** aggregates or collapses rows/series; preserve the dimensions you need.
- **Organize fields:** renames, hides, or reorders fields; does not fix duplicate source keys.

Inspect output after each transformation; never assume similarly named transforms behave identically.

### 6.5. Transformation Order Is Logic

An example valid order:

1. Labels to fields to promote `service`/`environment` into fields.
2. Filter fields to retain join keys and target values.
3. Join by field on composite `service_env_key` if UI allows one field, or `service + environment` if multi-field join is supported.
4. Organize fields to rename and order columns.
5. Calculate field to derive ratios if not computed in the query.

If Join runs before `service` becomes a field, the key does not exist. If Filter fields drops `environment` before Join, the join mixes environments. If Reduce runs too early, timestamps/series collapse prematurely and break intended grain.

## 7. Row Multiplication Example: One Service with Two Owner Records

### 7.1. Input Data

Query A returns metrics aggregated by service/environment at one timestamp:

| time | service | environment | error_ratio |
| --- | --- | --- | ---: |
| 10:00 | checkout | staging | 0.05 |
| 10:00 | inventory | staging | 0.01 |
| 10:00 | payment | production | 0.02 |

Query B returns service metadata:

| service | environment | owner | team |
| --- | --- | --- | --- |
| checkout | staging | Alice | payments |
| checkout | staging | Bob | platform |
| inventory | staging | Carol | platform |
| payment | production | Dave | commerce |

Query A has 3 rows; Query B has 4 rows. Joining on `service + environment` pairs `checkout` with two rows in B; `inventory` and `payment` each match one row.

### 7.2. Post-Join Output

| service | environment | error_ratio | owner | team |
| --- | --- | ---: | --- | --- |
| checkout | staging | 0.05 | Alice | payments |
| checkout | staging | 0.05 | Bob | platform |
| inventory | staging | 0.01 | Carol | platform |
| payment | production | 0.02 | Dave | commerce |

Output has **4 rows**, not 3. `checkout`'s `error_ratio=0.05` appears twice because two metadata rows matched. If a subsequent transformation sums `error_ratio` by environment, `checkout` gets double-counted. In a table, viewers may mistake it for two distinct checkout services.

### 7.3. Choosing the Right Business Model

Before fixing, ask: does `checkout` genuinely have two co-owners, or is the dimension table duplicated?

- If each service/environment has one primary owner, normalize Query B to return one unique row per agreed ownership rule.
- If multiple owners are legitimate, outputting two rows can be valid—but never sum service-level metrics across them as though they were two services; clearly present one metric linked to multiple owners or split via a defined weighting rule.
- If ownership changes over time, use effective dates and select the record active at metric time rather than joining purely on service/environment.

### 7.4. Normalizing Dimensions in SQL with Explicit Rules

Example picking the newest active record by `updated_at`, using `owner_id` as a deterministic tie-breaker:

~~~sql
WITH ranked_owner AS (
  SELECT
    service,
    environment,
    owner,
    team,
    ROW_NUMBER() OVER (
      PARTITION BY service, environment
      ORDER BY updated_at DESC, owner_id ASC
    ) AS rn
  FROM service_catalog
  WHERE is_active = TRUE
)
SELECT
  service,
  environment,
  owner,
  team
FROM ranked_owner
WHERE rn = 1;
~~~

Use this only if the business rule truly states "the latest active record is primary owner." `ROW_NUMBER()` does not discover truth; it enforces the chosen sort rule. If records have validity windows, apply time predicates and handle gaps with no active record.

### 7.5. Verifying Uniqueness After Normalization

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS rows_per_key
FROM (
  SELECT service, environment, owner, team
  FROM service_catalog_current_owner
) AS dimension
GROUP BY service, environment
HAVING COUNT(*) > 1;
~~~

Expected output is **0 rows** when targeting one-to-one per service/environment. If rows appear, do not promote to production dashboards until confirming whether those duplicates are valid.

## 8. Missing Rows Example: Inner Join Drops Metadata-Less Service

### 8.1. Source Data

Query A has three metrics rows:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout | staging | 2.0 |
| inventory | staging | 1.2 |
| payment | staging | 0.8 |

Query B has metadata for `checkout` and `payment`, while `inventory` is unregistered:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| payment | staging | Dave |

### 8.2. Outcomes by Join Type

| Join Type | Row Count | Result |
| --- | ---: | --- |
| Inner | 2 | `inventory` disappears |
| Outer join preserving unmatched keys per mode | 3 | `inventory` stays with `owner = null` |
| Left join A → B in SQL | 3 | `inventory` stays with `owner = null` |
| Right join (`A RIGHT JOIN B`) in SQL | 2 | Keeps metadata side B; in fixture both metadata rows match metrics |

For health metrics dashboards, **preserving all metrics rows** is generally right: missing metadata should surface as a data gap. If the dashboard specifically scopes to "approved catalog services only," inner join may be intentional. Choose join types from the dashboard's operational question, not to make tables look tidy.

### 8.3. Never Replace Null with Fake Strings That Hide Coverage Gaps

You may render `owner = "Unknown"` for readability, provided you keep a missing-metadata flag or separate coverage panel. If every null gets replaced by a placeholder owner with no tracking, the catalog gap never gets fixed.

For instance, a table can include a computed `metadata_status` field marked `missing` when `owner` is null. Never write `Unknown` back as a real owner in the source catalog.

### 8.4. Missing 5xx Series Does Not Automatically Mean Zero

Prometheus creates label-set series only after instrumentation/exporters emit samples. If a service has never emitted an HTTP 5xx, `code="500"` may not exist yet. A query filtering solely for 5xx will omit that service even when it serves healthy traffic.

Example query producing 0 5xx rate for every traffic-bearing service:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      code=~"5.."
    }[5m]
  )
)
or on (environment, service)
(
  0 *
  sum by (environment, service) (
    rate(http_requests_total[5m])
  )
)
~~~

The right-hand side emits 0 for services with traffic yet no 5xx series; `or on` preserves left-hand values whenever present. This does not fabricate services lacking traffic and does not replace scrape health checks. Both sides must represent the exact same population and label keys per instrumentation.

## 9. PromQL Vector Matching Can Also Multiply or Drop Series

### 9.1. Mathematical Joins Across Vectors

PromQL arithmetic binary operators pair samples across two instant vectors using label matching rules. By default, label sets must match per vector matching rules. Use `on(...)` to specify matching labels or `ignoring(...)` to exclude specific labels.

Example error ratio:

~~~promql
sum by (environment, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on (environment, service)
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

Both sides aggregate to `environment, service`, yielding a ratio per service/environment. If the two sides aggregate to different keys, division may drop matches or pair unexpectedly.

### 9.2. One-to-Many Vector Matching

Example attaching owner metadata from an info metric:

~~~promql
sum by (environment, service, instance) (
  rate(http_requests_total[5m])
)
* on (environment, service) group_left(owner)
service_owner_info
~~~

Assuming `service_owner_info` has value 1 and each environment/service pair has **one** metadata series, the left side keeps `instance` (many pods per service); `group_left(owner)` lets multiple left series match one right series per key while copying the `owner` label into output.

If the right side has two `service_owner_info` series for the same service/environment (e.g., Alice and Bob), the match is no longer valid many-to-one; Prometheus raises a many-to-many / duplicate matching labels error. `group_left` does not deduplicate. Fix the dimension data or adjust the representation model.

### 9.3. `on`, `ignoring`, `group_left`, and `group_right` Modifiers

- `on(service, environment)`: only listed labels determine matching.
- `ignoring(instance)`: ignores `instance` during matching while retaining all other labels.
- `group_left(...)`: allows multiple left series to match one right series per key.
- `group_right(...)`: allows multiple right series to match one left series per key.

Group modifiers do not permit arbitrary many-to-many arithmetic. One side must remain unique across the matching key. Read PromQL error text and check series counts/labels on both sides whenever seeing `many-to-many matching not allowed` or duplicate series.

### 9.4. Never Aggregate Away Needed Keys Before Matching

To compare canary vs. stable, do not collapse both into `sum by(service)` before using the version label. To isolate regions, keep `region`. To enforce tenant boundaries, preserve tenant/cluster per design. Fewer series at the cost of losing diagnostic dimensions is not always better.

## 10. Reading Data Frames and Transformations Step by Step

### 10.1. Inspect Frame Shape

Before Join by field, inspect data and verify:

- How many frames do Query A and Query B return?
- What are the exact field names?
- Is the join key a field or only label metadata?
- Is the key type string, number, or time?
- Does a frame contain multiple rows across timestamps?
- Are there duplicate non-key field names across frames?
- Does the datasource return long or wide format?

If `service` remains label metadata rather than a field, apply Labels to fields or adjust query output. Then confirm field `service` exists before choosing it as a join key.

### 10.2. Debugging Sequence

1. Run A, inspect frame A.
2. Run B, inspect frame B.
3. Switch A/B to Table view if needed to inspect rows/fields clearly.
4. Verify key names, types, and uniqueness.
5. Add Join by field with one key first to observe output; then include environment/region.
6. Record row counts and duplicate keys post-join.
7. Add Organize fields / Filter fields only after join logic is solid.
8. Add Reduce / Group by / Calculate field only after verifying output grain.

Never stack another transformation to "patch" a join whose behavior you have not diagnosed. For example, Reduce may cut row count down yet destroy timestamps or service groups you needed to keep.

### 10.3. Time Series Grain Differs from Metadata Tables

Query A may return many samples per service across evaluation steps; Query B holds just one metadata row per service. Joining on `service` attaches metadata to every metric timestamp—this is one-to-one **per time point**, yet total output rows exceed the service count. Never compare a range query's row count against a dimension table's row count and assume row multiplication.

If metadata changes over time, determine which owner/team was active at each metric timestamp. Joining naively on `service` retroactively applies current owners to historical data, falsifying history. Use temporal joins or SQL effective-time logic before Grafana receives the frame.

### 10.4. When to Join in the Datasource Instead of Grafana

Prefer SQL/database or upstream pipeline processing when:

- Dimensions carry versions/effective dates requiring temporal joins.
- Uniqueness constraints or canonical owners are needed.
- Tables are large and browser joins consume excessive memory/CPU.
- Joins require complex business logic, weighting, or null handling.
- Results must be reused across multiple dashboards.

Grafana transformations fit lightweight, small-cardinality, presentation-focused joins. Never treat browser transformations as a replacement for a data modeling layer.

## 11. Diagnosing Missing Series by Root Cause

### 11.1. Label Selector Mismatch

Check common differences:

- `service` vs. `service_name`.
- `environment` vs. `env`.
- `status_code` vs. `code`.
- `pod` vs. `instance`.
- Casing or whitespace differences in label values.
- Regex variables failing to match multi-value/All as expected.

In Prometheus Explore, run a broad query first, then narrow down. Example:

~~~promql
count by (service, environment) (
  http_requests_total
)
~~~

Then test the exact selector:

~~~promql
count by (service, environment) (
  http_requests_total{
    service="checkout",
    environment="staging"
  }
)
~~~

If the broad query has series while the specific selector has none, the issue is label naming, values, or data population. Never slap `or vector(0)` onto a broken selector.

### 11.2. Scrape Target Down or Metric Not Exported

Check health:

~~~promql
up{job="checkout"}
~~~

- `up=1`: target scraped cleanly at that sample.
- `up=0`: target scraped, yet scrape failed.
- No `up` series: target may lack discovery/configuration, series went stale, or selector is wrong.

You can check:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

to detect missing `up` samples over 5 minutes. Understand selector scope and tenant; absence alone does not explain why. Inspect target discovery, Prometheus Targets page, scrape logs, and instrumentation.

### 11.3. Range Queries vs. Instant Queries

Range queries return multiple evaluation points across a window; instant queries evaluate at a single timestamp. Joining a range Query A with an instant Query B yields incompatible frame grains. Inspect query type/mode in the editor and output frames.

If current metadata must broadcast onto historical metric points, keep metadata at one row per key and verify how your Grafana version's transformation broadcasts/joins frames; if behavior is unclear, join in a datasource with deterministic semantics.

### 11.4. Step, Scrape Interval, and Lookback

Two Prometheus queries with identical start/end yet different steps produce misaligned timestamps. For instance, A steps every 15s while B steps every 30s; exact-match joining on `Time` matches only half the points. A 15s scrape interval also does not guarantee identical timestamps across targets due to scheduling and ingestion jitter.

Check:

- Absolute start/end of each query.
- Step, min interval, and max data points.
- Scrape interval and scrape gaps.
- Range selectors like `[5m]`.
- Prometheus lookback/staleness behavior.
- Timestamp fields parsed and converted by Grafana.

Never drop `Time` from a join intended to pair metrics point-by-point; doing so creates many-to-many rows across all timestamps of the same service.

### 11.5. Variables and Filters Dropping Series

A `service` dashboard variable may be set to All, multi-value, or empty. Check the interpolated query in Query Inspector and compare against a manual query. Verify `:regex`, escaping, and datasource compatibility.

Filter transformations can also drop rows post-join: Filter by value, Filter fields, Organize fields, or Reduce. Disable each filter step-by-step and log row counts. If raw data is intact yet rows disappear after filters, adjust predicates or field mappings rather than altering source queries.

## 12. Quantifying Cardinality and Row Counts

### 12.1. Calculate Expected Row Count Before Joining

For an equality join on key K, expected rows equal:

\[
N_{\text{join}} =
\sum_{k\in K_{\text{matched}}}
n_A(k)\times n_B(k)
\]

For a left outer join preserving all A rows, row count equals:

\[
N_{\text{left}} =
\sum_{k\in K_A}
n_A(k)\times
\begin{cases}
n_B(k), & n_B(k)>0\\
1, & n_B(k)=0
\end{cases}
\]

This assumes equality matching on normalized keys without temporal range predicates. If every key in B is unique, left-join row count equals A's row count. If B has duplicates, A rows multiply.

### 12.2. Counting Duplicate Metadata Series in Prometheus

For info metric `service_owner_info`, run:

~~~promql
count by (environment, service) (
  service_owner_info
) > 1
~~~

Any output series exceeding 1 flags multiple info series per environment/service. Inspect full label sets to see whether duplicates differ by `owner`, `team`, `source`, or `version`. If the info metric is scraped from multiple replicas, duplicates may stem from `instance`; determine whether replica labels must be removed before using it as a dimension.

### 12.3. Counting Duplicate Keys in SQL

~~~sql
SELECT
  service,
  environment,
  COUNT(*) AS matches
FROM service_catalog
WHERE is_active = TRUE
GROUP BY service, environment
ORDER BY matches DESC;
~~~

Compare against data intent:

- One-to-one: every matched key must have `matches = 1`.
- Optional metadata: keys may lack rows, yet unintended duplicates must not exist.
- Valid one-to-many: retain multiple rows and define display/aggregation; never sum repeated metrics.

### 12.4. Checking Row Multiplication in Grafana

Before joining, log counts:

- A rows = 3.
- B rows = 4.
- Distinct keys A = 3.
- Distinct keys B = 3.
- B duplicate keys = 1 (`checkout`/`staging`).
- Output rows = 4.

After normalizing B to one row per key, expected output = 3. If output still exceeds 3, inspect A for duplicates, missing keys, multi-timestamp frames, or downstream row-generating transforms.

## 13. Lab A — Diagnosing Row Multiplication

### 13.1. Input Fixture

Query A:

| service | environment | error_ratio |
| --- | --- | ---: |
| checkout | staging | 0.05 |
| inventory | staging | 0.01 |
| payment | production | 0.02 |

Query B:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| checkout | staging | Bob |
| inventory | staging | Carol |
| payment | production | Dave |

Join on `service + environment`.

### 13.2. Questions

1. How many rows are in Query A? How many in Query B?
2. Which key is duplicated in B?
3. How many rows appear in the join output?
4. Why does `checkout`'s error ratio appear twice?
5. If `sum(error_ratio)` runs after the join, how is `checkout` distorted?
6. What is the right fix if the business recognizes one primary owner?
7. What is the right fix if both Alice and Bob are valid co-owners?
8. Why can joining on `service` alone misassign environments?

### 13.3. Suggested Answers

- A has 3 rows; B has 4 rows.
- `checkout/staging` has 2 matches in B.
- Output has 4 rows: `checkout` appears twice, `inventory` once, `payment` once.
- The `checkout` metric repeats because one row in A matches two rows in B.
- Summing metrics post-join double-counts `checkout`.
- If one primary owner exists, normalize the dimension via business rules and enforce uniqueness before joining.
- If multiple valid co-owners exist, retain both links without summing service-level metrics as separate services; use a related view or weighted allocation.
- Joining on `service` alone merges staging and production when identical service names exist across both.

**Pass criteria:** compute accurate row counts, identify duplicate keys, and propose fixes at the proper layer without deleting valid data.

## 14. Lab B — Diagnosing Missing Series After a Join

### 14.1. Input Fixture

Query A metrics:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout | staging | 2.0 |
| inventory | staging | 1.2 |
| payment | staging | 0.8 |

Query B metadata:

| service | environment | owner |
| --- | --- | --- |
| checkout | staging | Alice |
| payment | staging | Dave |

Grafana transformation uses Inner join on `service + environment`.

### 14.2. Questions

1. Why did `inventory` disappear?
2. How many rows does Inner join return?
3. How many rows does an Outer/Left join keeping all metrics return?
4. What will `inventory`'s `owner` value be after an Outer join?
5. Should null be turned into 0?
6. If `inventory` has traffic yet no 5xx series, how should 0 error ratio be produced?
7. If Query A and B have `Time` fields with differing steps, what must you check?

### 14.3. Suggested Answers

- `inventory` has no matching metadata in B, so Inner join drops it.
- Inner join returns 2 rows.
- Left/outer join keeping all of A returns 3 rows.
- `inventory` gets `owner=null` or a missing field depending on frame/join behavior.
- Never turn null owner into 0; they are different data types and meanings. Display `Unknown` alongside a missing-metadata status if helpful.
- For 5xx, use a numerator-or-zero vector scoped strictly to traffic-bearing services as shown in Section 8.4; never generate series for zero-traffic services.
- Compare query range, step, timestamp type, scrape interval, and alignment; never strip `Time` from the join if per-timestamp pairing is needed.

**Pass criteria:** accurately explain inner/outer semantics, distinguish null from zero, and never mask metadata gaps.

## 15. Test Case Matrix and Acceptance Criteria

| ID | Test | Expected Outcome | PASS When |
| --- | --- | --- | --- |
| JOIN-01 | Run Query A independently | Accurate series/row count and keys | Raw evidence captured |
| JOIN-02 | Run Query B independently | Accurate row count and keys | Raw evidence captured |
| JOIN-03 | Inner join with missing key | Unmatched keys dropped | Behavior understood and intentional |
| JOIN-04 | Outer join with missing key | Row preserved; unmatched field null | Null not converted to zero |
| JOIN-05 | One-to-many join | Row count matches cardinality formula | Repeated metrics not summed |
| JOIN-06 | Duplicate dimension key | Keys with count > 1 detected | Canonical or one-to-many rule defined |
| JOIN-07 | `environment` omitted from join key | Test catches cross-environment match | Full composite key added |
| JOIN-08 | Key type mismatch | String/number mismatch detected | Types normalized intentionally |
| JOIN-09 | Case/whitespace mismatch | No silent mismatch | Canonical key applied |
| JOIN-10 | Different time steps | Timestamp mismatch detected | Shared grid or explicit temporal logic |
| JOIN-11 | Range vs. instant | Frame grain mismatch detected | Compatible query modes used |
| JOIN-12 | Prometheus 5xx series absent | Separates no-series from 0 errors | Zero synthesized only when traffic exists |
| JOIN-13 | Scrape target down | `up=0` or missing detected | Not displayed as healthy zero |
| JOIN-14 | Transformation order | Each step's output verified | Keys survive until Join |
| JOIN-15 | Variables / All / multi-value | Final query uses right selector | Query Inspector evidence captured |
| JOIN-16 | PromQL vector matching | No unintended many-to-many errors | Labels and uniqueness verified |
| JOIN-17 | Multi-tenant / region | No cross-scope joins | Boundary keys preserved |
| JOIN-18 | Final table / series count | Row/series count matches expected | No unintended multiplication or drops |

**PASS** when raw queries are valid, join keys are complete and type-matched, uniqueness fits cardinality, row counts match expectations, missing/null/zero are clearly separated, and final output is reproducible.

**FAIL** if the dashboard merely looks tidy while dropping services, multiplying metrics, mixing environments, or turning missing data into zero without controls.

**NOT TESTED** if only configuration was inspected without running queries/fixtures or without datasource runtime access.

## 16. Quick Troubleshooting Table

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Service vanishes | Inner join or key mismatch | Inspect A/B; test outer join to confirm missing key |
| Rows double | One B key matches twice | Count duplicate keys; normalize dimension |
| Staging merges with production | Joined on `service` alone | Add `environment`/`tenant`/`region` |
| Owner field null | No metadata match | Check catalog coverage; keep missing status |
| Time series has gaps | Differing timestamps/steps | Align time grid, range, and alignment |
| Join cannot find key | Label not yet a field | Use Labels to fields or adjust query output |
| Join explodes row count | Many-to-many / high cardinality | Estimate nA×nB; move join to datasource |
| PromQL reports many-to-many | No unique side in vector match | Normalize info series and grouping |
| 5xx panel missing healthy services | 5xx series not yet emitted | Conditional zero fallback gated on traffic |
| Panel shows 0 when scrape down | No Data turned into zero | Separate `up`/telemetry health from missing behavior |
| Historical metadata wrong | Current owner joined to past metrics | Use effective time / temporal join |
| Output wrong after Filter/Reduce | Transformation order or dropped fields | Disable step by step and inspect output |
| Fails only when All selected | Overly broad regex/interpolation | Query Inspector and check formatter |
| Explore accurate, panel wrong | Dashboard transformations differ | Compare panel query/options and frame output |

## 17. Pre-Release Checklist for Panels Using Joins

- [ ] Executed each query independently and saved raw evidence.
- [ ] Identified each source's grain: per service, per timestamp, per pod, or per owner.
- [ ] Join keys differentiate service, environment, and region/tenant where needed.
- [ ] Key fields share names, types, and canonical formatting.
- [ ] One-side uniqueness verified via counts/grouping.
- [ ] One-to-many joins are intentional or normalized under business rules.
- [ ] Pre-calculated expected row counts from side cardinalities.
- [ ] Inner/outer join type matches the dashboard question.
- [ ] Missing fields, null, zero, No Data, and stale are distinguished.
- [ ] Time range, query mode, step, and timestamp alignment match.
- [ ] Transformation order keeps join keys intact up to Join.
- [ ] Did not use Reduce/Group by to hide duplicates before understanding root cause.
- [ ] PromQL vector matching preserves right labels with a unique side for group modifiers.
- [ ] Counter rates computed per series before aggregation.
- [ ] Missing 5xx series zero-filled only when denominator/traffic exists.
- [ ] Environment and tenant boundaries remain isolated.
- [ ] Loki/Tempo links and correlation IDs preserved across frame reshaping.
- [ ] Query Inspector / panel inspector verified queries and frame outputs.
- [ ] Test cases JOIN-01 through JOIN-18 have documented outcomes and evidence.
- [ ] Dashboard clearly alerts viewers when metadata coverage or telemetry is incomplete.

**Conclusion:** When Grafana drops series or multiplies rows after a join, inspect each source independently first, determine the grain and uniqueness of join keys, and inspect outputs after each transformation. **Inner joins drop unmatched keys; one-to-many joins multiply rows by match count; time-series joins drop points when timestamps misalign.** Accept a dashboard only when final row/series counts, labels, timestamps, and values match known results.

## 18. Official References

- Grafana — Transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Join by field transformation: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/
- Grafana — Data frames: https://grafana.com/developers/plugin-tools/key-concepts/data-frames
- Grafana — Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-inspector/
- Prometheus — Querying basics and data model: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Operators and vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Instrumentation and metric naming: https://prometheus.io/docs/practices/naming/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/

Transformation names, data-frame shapes, and inspector UIs may vary across Grafana versions and datasource plugins. Consult documentation for your exact deployed version and verify actual output. Tables and numbers in this lesson are illustrative fixtures; this guide alone does not certify runtime dashboard PASS status or substitute for live Content QA verification.
